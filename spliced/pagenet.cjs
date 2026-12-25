// Loaded into HyperFrames' own process (planpage.py) when SPLICED_PAGE_ADDRESSES is set: it connects to this machine and to the hosts
// in SPLICED_PAGE_HOSTS, and to nothing else. Every connection Node makes (http, https, fetch) starts in Socket.connect.
"use strict";
const net = require("node:net");
const may = new Set((process.env.SPLICED_PAGE_HOSTS || "").split(" ").filter(Boolean));
const here = (h) => h === "localhost" || h === "::1" || (net.isIPv4(h) && h.startsWith("127."));
const connect = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  // connect(options), connect(port, host), connect(path), or one of these already put in a list by net.connect
  const given = Array.isArray(args[0]) ? args[0] : args;
  const o = given[0] !== null && typeof given[0] === "object" ? given[0] : typeof given[0] === "string" && !/^\d+$/.test(given[0]) ? { path: given[0] } : { host: typeof given[1] === "string" ? given[1] : undefined };
  const host = String(o.host || "localhost").toLowerCase().replace(/^\[|\]$/g, "");
  if (!o.path && !here(host) && !may.has(host)) {
    process.nextTick(() => this.destroy(Object.assign(new Error("Not on this page's list of addresses"), { code: "ECONNREFUSED" })));
    return this;
  }
  return connect.apply(this, args);
};
