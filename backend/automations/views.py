from django.db.models import Sum,Avg
from django.utils import timezone
from django.middleware.csrf import get_token
from rest_framework.permissions import AllowAny
from rest_framework.decorators import permission_classes
from rest_framework import viewsets
from rest_framework.decorators import api_view,action
from rest_framework.response import Response
from .models import Workflow,WorkflowStep,WorkflowExecution,ActivityEvent,AutomationEnquiry
from .serializers import WorkflowSerializer,WorkflowStepSerializer,ExecutionSerializer,ActivitySerializer,AutomationEnquirySerializer
from .services import generate_workflow_suggestion,run_lead_demo,run_support_demo,run_extraction_demo,run_message_demo

MAX_DEMO_INPUT_LENGTH=2000

class WorkflowViewSet(viewsets.ModelViewSet):
    queryset=Workflow.objects.prefetch_related("steps").all()
    serializer_class=WorkflowSerializer
    @action(detail=True,methods=["post"],url_path="run")
    def run(self,request,pk=None):
        workflow=self.get_object()
        if workflow.status!="active":
            return Response({"detail":"Only active workflows can be executed."},status=400)
        execution=WorkflowExecution.objects.create(workflow=workflow,input_data=request.data or {})
        try:
            steps=list(workflow.steps.all())
            if not steps:
                steps=[WorkflowStep.objects.create(workflow=workflow,name="Execution recorded",action_type="log",position=1)]
            completed=[]
            for step in steps:
                ActivityEvent.objects.create(workflow=workflow,execution=execution,message=f"Step {step.position}: {step.name} completed")
                completed.append({"name":step.name,"action_type":step.action_type,"position":step.position,"status":"completed"})
            workflow.runs+=1
            workflow.success_rate=round(((float(workflow.success_rate)*max(workflow.runs-1,0))+100)/workflow.runs,2)
            workflow.save(update_fields=["runs","success_rate","updated_at"])
            execution.status="success"
            execution.output_data={"steps":completed,"message":"Workflow completed successfully."}
            execution.finished_at=timezone.now()
            execution.save(update_fields=["status","output_data","finished_at"])
            event=ActivityEvent.objects.create(workflow=workflow,execution=execution,message=f"Workflow completed successfully — run #{workflow.runs}")
            return Response({"success":True,"execution":ExecutionSerializer(execution).data,"activity":ActivitySerializer(event).data})
        except Exception:
            execution.status="failed"
            execution.error="Workflow execution failed."
            execution.finished_at=timezone.now()
            execution.save(update_fields=["status","error","finished_at"])
            event=ActivityEvent.objects.create(workflow=workflow,execution=execution,message="Workflow execution failed")
            return Response({"success":False,"execution":ExecutionSerializer(execution).data,"activity":ActivitySerializer(event).data},status=500)

class WorkflowStepViewSet(viewsets.ModelViewSet):
    queryset=WorkflowStep.objects.select_related("workflow").all()
    serializer_class=WorkflowStepSerializer
    def get_queryset(self):
        qs=super().get_queryset()
        workflow_id=self.request.query_params.get("workflow")
        return qs.filter(workflow_id=workflow_id) if workflow_id else qs

class ExecutionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset=WorkflowExecution.objects.select_related("workflow").all()
    serializer_class=ExecutionSerializer

class ActivityViewSet(viewsets.ReadOnlyModelViewSet):
    queryset=ActivityEvent.objects.select_related("workflow","execution").all()
    serializer_class=ActivitySerializer

@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status":"ok","service":"AI Business Automation Dashboard"})

@api_view(["GET"])
@permission_classes([AllowAny])
def dashboard(request):
    if not request.user.is_staff:
        return Response({"staff": False, "workflows": [], "activity": [], "executions": [],
                         "automations": 0, "active": 0, "total_runs": 0,
                         "failed_runs": 0, "average_success_rate": 0})
    qs=Workflow.objects.all()
    total_runs=qs.aggregate(total=Sum("runs"))["total"] or 0
    executions=WorkflowExecution.objects.all()
    return Response({"staff":True,"csrf":get_token(request),"automations":qs.count(),"active":qs.filter(status="active").count(),"total_runs":total_runs,"failed_runs":executions.filter(status="failed").count(),"average_success_rate":round(float(qs.aggregate(avg=Avg("success_rate"))["avg"] or 0),1),"workflows":WorkflowSerializer(qs[:10],many=True).data,"activity":ActivitySerializer(ActivityEvent.objects.select_related("workflow","execution")[:10],many=True).data,"executions":ExecutionSerializer(executions.select_related("workflow")[:10],many=True).data})

@api_view(["POST"])
@permission_classes([AllowAny])
def ai_suggest(request):
    description=request.data.get("description","").strip()
    if not description:return Response({"detail":"description is required"},status=400)
    if len(description)>MAX_DEMO_INPUT_LENGTH:return Response({"detail":f"description must be {MAX_DEMO_INPUT_LENGTH} characters or fewer."},status=400)
    return Response(generate_workflow_suggestion(description))

@api_view(["POST"])
@permission_classes([AllowAny])
def demo_lead(request):
    enquiry=request.data.get("enquiry","").strip()
    if not enquiry:return Response({"detail":"enquiry is required"},status=400)
    if len(enquiry)>MAX_DEMO_INPUT_LENGTH:return Response({"detail":f"enquiry must be {MAX_DEMO_INPUT_LENGTH} characters or fewer."},status=400)
    return _run_demo(run_lead_demo(enquiry))

@api_view(["POST"])
@permission_classes([AllowAny])
def demo_support(request):
    question=request.data.get("question","").strip()
    if not question:return Response({"detail":"question is required"},status=400)
    if len(question)>MAX_DEMO_INPUT_LENGTH:return Response({"detail":f"question must be {MAX_DEMO_INPUT_LENGTH} characters or fewer."},status=400)
    return _run_demo(run_support_demo(question))

@api_view(["POST"])
@permission_classes([AllowAny])
def demo_extract(request):
    text=request.data.get("text","").strip()
    if not text:return Response({"detail":"text is required"},status=400)
    if len(text)>MAX_DEMO_INPUT_LENGTH:return Response({"detail":f"text must be {MAX_DEMO_INPUT_LENGTH} characters or fewer."},status=400)
    return _run_demo(run_extraction_demo(text))

@api_view(["POST"])
@permission_classes([AllowAny])
def demo_message(request):
    purpose=request.data.get("purpose","").strip()
    recipient=request.data.get("recipient","").strip()
    tone=request.data.get("tone","Professional").strip()
    context=request.data.get("context","").strip()
    if not purpose or not recipient or not context:return Response({"detail":"purpose, recipient and context are required"},status=400)
    if any(len(value)>MAX_DEMO_INPUT_LENGTH for value in (purpose,recipient,tone,context)):return Response({"detail":f"message fields must be {MAX_DEMO_INPUT_LENGTH} characters or fewer."},status=400)
    return _run_demo(run_message_demo(purpose,recipient,tone,context))

def _run_demo(result):
    # A public preview must never mutate staff workflows or retain visitor input.
    return Response({"success": True, "demo": result})


@api_view(["POST"])
@permission_classes([AllowAny])
def automation_enquiry(request):
    serializer=AutomationEnquirySerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"detail":"Please provide a valid name, email, business process, and optional integration.","errors":serializer.errors},status=400)
    enquiry=serializer.save()
    return Response({"success":True,"message":"Enquiry received. This demo stores the request for follow-up; no external message is sent.","enquiry":AutomationEnquirySerializer(enquiry).data},status=201)
