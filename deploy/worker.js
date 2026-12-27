// Gruha Studio on Cloudflare: Worker + Container (Python pipeline) + R2 (published files).
// Pattern from https://developers.cloudflare.com/containers/get-started/ (Durable Object Container API).
import { DurableObject } from "cloudflare:workers";
import { handle } from "./router.js";

const PORT = 8080;
const INACTIVITY_TIMEOUT_MS = 60 * 1000;   // sleep a minute after the last publish

export class StudioContainer extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.starting = undefined;
    this.monitoring = undefined;
    const container = ctx.container;
    if (container?.running) {
      void ctx.blockConcurrencyWhile(() => container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS));
      this.observeExit();
    }
  }

  async fetch(request) {
    this.starting ??= this.startAndWaitForPort().finally(() => { this.starting = undefined; });
    await this.starting;
    const url = new URL(request.url);
    url.protocol = "http:";
    url.host = "container";
    const forwarded = new Request(url, request);
    forwarded.headers.delete("host");
    return this.ctx.container.getTcpPort(PORT).fetch(forwarded);
  }

  async startAndWaitForPort() {
    const container = this.ctx.container;
    if (!container.running) {
      container.start({
        image: container.images.base,
        instance: "standard-1",          // 1/2 vCPU, 4 GiB: brochure + reel take well under a minute
        enableInternet: false,           // the template writer needs no network
      });
    }
    this.observeExit();
    await container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS);
    const port = container.getTcpPort(PORT);
    for (let attempt = 0; attempt < 150; attempt++) {
      try {
        const res = await port.fetch("http://container/health", { signal: AbortSignal.timeout(1000) });
        await res.body?.cancel();
        if (res.ok) return;
      } catch { /* not listening yet */ }
      await scheduler.wait(200);
    }
    throw new Error("Studio container did not become ready on port 8080");
  }

  observeExit() {
    if (this.monitoring) return;
    this.monitoring = this.ctx.container.monitor()
      .catch(err => console.error("Studio container failed:", err))
      .finally(() => { this.monitoring = undefined; });
    this.ctx.waitUntil(this.monitoring);
  }
}

export default { fetch: (request, env) => handle(request, env) };
