import { chromium } from "playwright-core";
import { preview } from "vite";
import assert from "node:assert/strict";

const server = await preview({ preview: { host: "127.0.0.1", port: 4179 } });
const base = server.resolvedUrls.local[0];
let browser;
try {
  browser = await chromium.launch({ channel: "chrome", headless: true, args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
  for (const width of [375, 1366]) {
    const page = await browser.newPage({
      viewport: { width, height: 840 }, permissions: ["geolocation", "camera"],
      geolocation: { latitude: 24.86, longitude: 67, accuracy: 8 },
    });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    let checkIn;
    let enrolled = false;
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.pathname.startsWith("/api/")) {
        const endpoint = url.pathname.split("/").pop();
        if (endpoint === "check-in") checkIn = route.request().postDataJSON();
        if (url.pathname.includes("/faces/") && route.request().method() === "POST") {
          const parts = route.request().postDataBuffer().toString("latin1");
          enrolled = parts.split('name="images"').length === 4 && parts.includes('name="consent"');
        }
        if (endpoint === "check-in-camera" && route.request().postDataBuffer().includes('name="image"')) {
          checkIn = { camera: true };
        }
        const fixtures = {
          status: { setupComplete: false }, policy: { requireFace: enrolled, enrolled, radius: 150 },
          fixture: { enrolled, full_name: "Demo Employee" },
          settings: { office_lat: 24.86, office_lng: 67, radius_m: 150 },
          today: checkIn ? { check_in: new Date().toISOString(), status: "present" } : null,
        };
        return route.fulfill({ contentType: "application/json", body: JSON.stringify(
          endpoint in fixtures ? fixtures[endpoint] : []) });
      }
      return url.href.startsWith(base) ? route.continue() : route.abort();
    });
    await page.goto(base + "first-run");
    const map = page.locator(".leaflet-container");
    await map.click({ position: { x: 120, y: 130 } });
    await page.getByText("Office centre selected").waitFor();
    await page.getByRole("button", { name: "300 m", exact: true }).click();
    assert.equal(await page.getByRole("spinbutton").inputValue(), "300");
    await page.evaluate(() => { localStorage.setItem("role","admin"); localStorage.setItem("token","fixture"); });
    await page.goto(base + "admin/company");
    await page.getByText("Office centre selected").waitFor();
    await page.getByText("Use my location").click();
    await page.locator(".leaflet-overlay-pane path").first().waitFor();
    await page.evaluate(() => localStorage.setItem("role","employee"));
    await page.goto(base + "employee/attendance");
    await page.getByText("Check in with location").click();
    await page.getByText("present", { exact: false }).first().waitFor();
    assert.deepEqual(checkIn, { lat: 24.86, lng: 67, accuracyM: 8 });
    checkIn = null;
    await page.evaluate(() => localStorage.setItem("role","hr"));
    await page.goto(base + "hr/employees/fixture");
    await page.getByRole("checkbox").check();
    for (const label of ["Start enrollment", "Capture photo", "Capture photo", "Capture and enroll"]) {
      await page.getByRole("button", { name: label, exact: true }).click();
    }
    await page.getByText(/Enrolled[.] Check-in/).waitFor();
    assert.equal(enrolled, true);
    await page.evaluate(() => localStorage.setItem("role","employee"));
    await page.goto(base + "employee/attendance");
    await page.getByText("Check in with face and location").click();
    await page.getByText("Verify and check in").click();
    await page.getByText("present", { exact: false }).first().waitFor();
    assert.equal(checkIn.camera, true);
    assert.deepEqual(errors, []);
    console.log("PASS", width, "map, radius, office settings, GPS, enrollment and camera check-in");
    await page.close();
  }
} finally {
  await browser?.close();
  server.httpServer.close();
}
