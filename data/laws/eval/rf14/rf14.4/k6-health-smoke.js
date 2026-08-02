import http from "k6/http";
import { check } from "k6";

export const options = {
  vus: 1,
  iterations: 3,
  maxRedirects: 0,
  thresholds: {
    http_req_failed: ["rate==0"],
    http_req_duration: ["p(95)<1000"],
  },
};

export default function () {
  const response = http.get("http://127.0.0.1:8000/health/ready", {
    headers: { Host: "local-apihoidapgiaothong.example.test" },
    timeout: "5s",
  });
  check(response, { "health ready is 200": (result) => result.status === 200 });
}
