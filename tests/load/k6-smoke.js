// Нагрузочный тест (ЛЗ 11, проверка НФТ-01): k6 run -e BASE=http://localhost:8000 tests/load/k6-smoke.js
// Требование: 200 одновременных пользователей, p95 < 800 мс, ошибок < 1 %.
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE || 'http://localhost:8000';
const USER = __ENV.USER || 'student';
const PASS = __ENV.PASS || 'campus-demo-2026';

export const options = {
  stages: [
    { duration: '30s', target: 50 },
    { duration: '1m', target: 200 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<800'],
    http_req_failed: ['rate<0.01'],
  },
};

export function setup() {
  const page = http.get(`${BASE}/accounts/login/`);
  const csrf = page.cookies.csrftoken[0].value;
  const res = http.post(`${BASE}/accounts/login/`, { username: USER, password: PASS, csrfmiddlewaretoken: csrf },
    { headers: { Referer: `${BASE}/accounts/login/` }, redirects: 0 });
  return { session: res.cookies.sessionid[0].value };
}

export default function (data) {
  const params = { cookies: { sessionid: data.session } };
  const pages = ['/', '/tickets/', '/kb/', '/community/', '/tickets/services/'];
  const r = http.get(`${BASE}${pages[Math.floor(Math.random() * pages.length)]}`, params);
  check(r, { 'status 200': (x) => x.status === 200 });
  sleep(1);
}
