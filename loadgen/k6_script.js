// k6 open-model arrival-rate scenario for the mock API.
//   k6 run -e RPS=200 -e DURATION=20s -e BASE_URL=http://127.0.0.1:8080 --summary-export out/k6.json loadgen/k6_script.js
import http from 'k6/http';
import { check } from 'k6';

const RPS = parseInt(__ENV.RPS || '100');
export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  scenarios: {
    open_model: {
      executor: 'constant-arrival-rate',   // arrival rate independent of response time = open loop
      rate: RPS, timeUnit: '1s', duration: __ENV.DURATION || '20s',
      preAllocatedVUs: Math.max(50, RPS), maxVUs: Math.max(500, RPS * 4),
    },
  },
};
export default function () {
  const res = http.get(`${__ENV.BASE_URL || 'http://127.0.0.1:8080'}/api/work`, { timeout: '5s' });
  check(res, { 'status is 200': (r) => r.status === 200 });
}
