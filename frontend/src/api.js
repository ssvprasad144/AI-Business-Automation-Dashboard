const API_BASE=import.meta.env.VITE_API_BASE_URL||"http://127.0.0.1:8000/api";
export const adminURL = new URL("/admin/", new URL(API_BASE, location.href)).href;
let csrf;
async function request(path, options={}) {
  const staff = /^\/(dashboard|workflows|steps|activity|executions)\//.test(path);
  const headers = {"Content-Type":"application/json", ...options.headers};
  if (staff && options.method === "POST") {
    if (!csrf) throw new Error("Staff sign-in required");
    headers["X-CSRFToken"] = csrf;
  }
  const res = await fetch(API_BASE+path, {...options, headers, credentials:staff?"include":"omit", cache:"no-store"});
  if (!res.ok) throw new Error("API request failed: "+res.status);
  const data = await res.json();
  if (path === "/dashboard/") csrf = data.csrf;
  return data;
}
export const getDashboard=()=>request("/dashboard/");
export const createWorkflow=(payload)=>request("/workflows/",{method:"POST",body:JSON.stringify(payload)});
export const getWorkflows=()=>request("/workflows/");
export const runWorkflow=(id)=>request(`/workflows/${id}/run/`,{method:"POST"});
export const getActivity=()=>request("/activity/");
export const getExecutions=()=>request("/executions/");
export const runLeadDemo=(enquiry)=>request("/demo/lead/",{method:"POST",body:JSON.stringify({enquiry})});
export const runSupportDemo=(question)=>request("/demo/support/",{method:"POST",body:JSON.stringify({question})});
export const runExtractDemo=(text)=>request("/demo/extract/",{method:"POST",body:JSON.stringify({text})});
export const runMessageDemo=(payload)=>request("/demo/message/",{method:"POST",body:JSON.stringify(payload)});
export const getSteps=(workflowId)=>request(`/steps/?workflow=${workflowId}`);
export const createStep=(payload)=>request("/steps/",{method:"POST",body:JSON.stringify(payload)});

export const submitEnquiry=(payload)=>request("/enquiry/",{method:"POST",body:JSON.stringify(payload)});
