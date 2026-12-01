import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  duration: "20s",
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<1000"],
  },
};

const API = __ENV.QA_API_URL || "http://qa_backend:8000";
const PASS = __ENV.QA_TEAM_PASSWORD || "Qa_Team_Isolated_2026!";

export function setup() {
  const res = http.post(
    `${API}/api/v1/auth/login`,
    { username: "team_retailer_1", password: PASS },
    { headers: { "Content-Type": "application/x-www-form-urlencoded" } }
  );
  return { token: res.json("access_token") };
}

export default function (data) {
  const headers = { Authorization: `Bearer ${data.token}` };
  const r1 = http.get(`${API}/api/v1/health`);
  check(r1, { "health 200": (r) => r.status === 200 });

  const r2 = http.get(`${API}/api/v1/stores?lat=12.9716&lon=77.5946&radius_km=15`);
  check(r2, { "stores 200": (r) => r.status === 200 });

  const r3 = http.get(`${API}/api/v1/products?limit=50`);
  check(r3, { "products 200": (r) => r.status === 200 });

  const r4 = http.get(`${API}/api/v1/retailer/pickups?limit=50`, { headers });
  check(r4, { "pickups 200": (r) => r.status === 200 });

  const r5 = http.get(`${API}/api/v1/forecasts/compare`);
  check(r5, { "forecasts compare 200": (r) => r.status === 200 });

  sleep(0.3);
}
