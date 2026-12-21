#!/usr/bin/env node
// DEV-ONLY stand-in for the gateway's operator gate. In the real stack the
// gateway verifies the operator's credential and adds `X-Tun-Operator`; a dev
// builder published on 127.0.0.1:8001 has no gateway, so a browser would get
// 401. This proxy adds the marker for requests that arrive on 127.0.0.1 and
// streams the response untouched (it never buffers, so the measure pass's
// server-sent events reach the browser as they are produced).
//
//   node dev/dev-gateway.js [listenPort=8081] [upstreamPort=8001]
// Binds loopback only. Never deploy this.
import http from "node:http";

const listen = Number(process.argv[2] || 8081);
const upstream = Number(process.argv[3] || 8001);
http
  .createServer((req, res) => {
    const up = http.request(
      { host: "127.0.0.1", port: upstream, method: req.method, path: req.url, headers: { ...req.headers, "x-tun-operator": "1" } },
      (r) => {
        res.writeHead(r.statusCode, r.headers);
        r.pipe(res);
      }
    );
    up.on("error", (err) => {
      res.writeHead(502);
      res.end(String(err.message));
    });
    req.pipe(up);
  })
  .listen(listen, "127.0.0.1", () => console.log(`dev gateway on http://127.0.0.1:${listen} -> builder :${upstream}`));
