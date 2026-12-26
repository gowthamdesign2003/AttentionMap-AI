import { bundle } from "@remotion/bundler";
import {
  renderStill,
  selectComposition,
  openBrowser,
} from "@remotion/renderer";
const serveUrl = await bundle({ entryPoint: "./film.tsx" });
const executable = process.env.CHROME;
const browser = await openBrowser("chrome", { browserExecutable: executable });
try {
  for (const id of ["Wide", "Social"]) {
    const opts = {
      serveUrl,
      browserExecutable: executable,
      puppeteerInstance: browser,
    };
    const composition = await selectComposition({ ...opts, id });
    for (const t of [
      2, 5, 8, 13, 15, 18, 22, 24, 27, 31, 35, 40, 43, 45, 49, 52, 54, 57, 60,
      62, 65, 68, 73, 76, 79, 84,
    ]) {
      await renderStill({
        ...opts,
        composition,
        output: "work/" + id + t + ".jpg",
        imageFormat: "jpeg",
        scale: 0.45,
        frame: 30 * t,
      });
    }
  }
} finally {
  await browser.close({ silent: true });
}
