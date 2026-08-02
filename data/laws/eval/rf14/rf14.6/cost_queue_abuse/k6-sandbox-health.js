import http from "k6/http";
import { check } from "k6";

export const options = { vus: Number(__ENV.VUS || 5), duration: __ENV.DURATION || "30s", thresholds: { http_req_failed: ["rate==0"], http_req_duration: ["p(95)<1500"] } };
export default function () { const r=http.get(__ENV.SANDBOX_URL || "https://127.0.0.1:8444/health/ready", { insecureSkipTLSVerify: true, timeout:"5s" }); check(r,{"sandbox ready":x=>x.status===200}); }
