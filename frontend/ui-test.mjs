import { chromium } from "playwright-core";
import { preview } from "vite";
import assert from "node:assert/strict";

const demo = process.argv.includes("--demo");
const server = await preview({ preview: { host:"127.0.0.1", port:4179 } });
const base = server.resolvedUrls.local[0];
let browser;
try {
  for (const width of [390,1366]) {
  browser = await chromium.launch({
    ...(process.env.CHROMIUM_PATH ? { executablePath:process.env.CHROMIUM_PATH } : { channel:"chrome" }),
    headless:true, args:["--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--no-zygote","--single-process","--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"],
  });
    const page = await browser.newPage({ viewport:{width,height:840},
      permissions:demo ? [] : ["geolocation","camera"],
      ...(demo ? {} : {geolocation:{latitude:24.86,longitude:67,accuracy:8}}),
    });
    page.setDefaultTimeout(12000);
    const errors = []; page.on("pageerror",e=>errors.push(e.message));
    let enrolled=false, selectedAvatar, checkIn, setting={company_name:"Demo Company",office_start:"09:00",grace_minutes:15,weekend:"Sat-Sun",office_lat:demo?0:24.86,office_lng:demo?0:67,radius_m:150};
    await page.route("**/*", async route => {
      const url=new URL(route.request().url()), path=url.pathname, method=route.request().method();
      if(url.hostname==="tile.openstreetmap.org")return route.fulfill({contentType:"image/png",body:Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jNqUAAAAASUVORK5CYII=","base64")});
      if (!path.startsWith("/api/")) return url.href.startsWith(base) ? route.continue():route.abort();
      const headers={"access-control-allow-origin":"*","access-control-allow-headers":"*","access-control-allow-methods":"GET, POST, PUT, DELETE, OPTIONS"};
      const reply=(body,status=200)=>route.fulfill({status,headers,contentType:"application/json",body:JSON.stringify(body)});
      if(method==="OPTIONS")return reply({});
      if(path.endsWith("/setup/status"))return reply({setupComplete:true,publicDemo:demo});
      if(path.endsWith("/analytics/admin"))return reply({kpi:{headcount:1,attrition_ytd:0,payroll_cost:0,avg_salary:0,avg_tenure_months:0},gender_split:{},headcount_by_dept:[],payroll_by_month:[],avg_salary_by_designation:[],audit_feed:[]});
      if(path.endsWith("/attendance/policy"))return reply({requireFace:true,enrolled,radius:setting.radius_m,publicDemo:demo,officeLat:setting.office_lat,officeLng:setting.office_lng});
      if(path.endsWith("/admin/settings")) {
        if(method==="PUT")setting=route.request().postDataJSON();
        return reply(setting);
      }
      if(path.endsWith("/demo-enroll")) {
        const body=route.request().postDataJSON();
        assert.deepEqual(body,{avatar:"sample-b",consent:true});
        selectedAvatar=body.avatar; enrolled=true; return reply({enrolled:true});
      }
      if(path.endsWith("/enroll-face")) {
        const parts=route.request().postDataBuffer().toString("latin1");
        assert.equal(parts.split('name="images"').length,4);
        assert.ok(parts.includes('name="consent"')); enrolled=true; return reply({enrolled:true});
      }
      if(path.endsWith("/demo-check-in")){
        const body=route.request().postDataJSON();
        if(body.avatar!==selectedAvatar || body.position!=="inside")return reply({detail:"Simulated verification failed"},403);
        checkIn={source:"demo-simulated",check_in:new Date().toISOString(),status:"present"};return reply({ok:true});
      }
      if(path.endsWith("/check-in-camera")){
        const parts=route.request().postDataBuffer().toString("latin1");
        assert.ok(parts.includes('name="image"') && parts.includes('name="lat"') && parts.includes('name="accuracyM"'));
        checkIn={source:"camera",check_in:new Date().toISOString(),status:"present"};return reply({ok:true});
      }
      if(path.endsWith("/today"))return reply(checkIn||null);
      if(path.endsWith("/auth/me"))return reply({full_name:"Demo Employee",role:"employee"});
      if(path.includes("/attendance/faces/"))return reply({enrolled,simulated:demo});
      if(path==="/api/employees")return reply({items:[],total:0});
      if(path.includes("/api/employees/fixture"))return reply({full_name:"Demo Employee",email:"employee@example.com",status:"active"});
      return reply([]);
    });
    await page.goto(base+"login");
    await page.evaluate(()=>{localStorage.setItem("role","admin");localStorage.setItem("token","fixture");});
    await page.goto(base+"admin/company");
    await page.locator(".leaflet-container").click({position:{x:120,y:130}});
    await page.getByText("Office centre selected").waitFor();
    if(demo)assert.equal(await page.getByText("Use my location").count(),0);
    else await page.getByText("Use my location").click();
    await page.getByRole("button",{name:"300 m",exact:true}).click();
    await page.getByRole("button",{name:"Save Settings",exact:true}).click();
    await page.getByText("✔ Saved").waitFor();
    assert.equal(Number(setting.radius_m),300);
    if(demo)assert.ok(Number.isFinite(setting.office_lat) && Number.isFinite(setting.office_lng) && (setting.office_lat!==0 || setting.office_lng!==0));
    await page.getByRole("link",{name:"Leave Approvals",exact:true}).click();
    await page.getByRole("heading",{name:"Leave Approvals",exact:true}).waitFor();
    for (const blocked of ["hr/attendance","hr/salary","hr/payroll","hr/dashboard","hr/export"]){
      await page.goto(base+blocked);
      await page.waitForURL("**/admin/dashboard");
      assert.equal(await page.getByRole("heading",{name:"Leave Approvals",exact:true}).count(),0);
    }
    await page.evaluate(()=>localStorage.setItem("role","hr"));
    await page.goto(base+"hr/employees");
    await page.getByRole("heading",{name:"Employees (0)"}).waitFor();
    assert.equal(await page.getByRole("link",{name:"+ Register"}).count(),0);
    await page.getByRole("link",{name:"Leave Approvals",exact:true}).click();
    await page.getByRole("heading",{name:"Leave Approvals",exact:true}).waitFor();
    await page.evaluate(()=>localStorage.setItem("role","employee"));
    await page.goto(base+"employee/attendance");
    await page.waitForURL("**/employee/enroll");
    if(demo){
      await page.getByRole("button",{name:"Sample B",exact:true}).click();
      await page.getByRole("checkbox").check();
      await page.getByRole("button",{name:"Enroll sample identity"}).click();
    }else{
      await page.getByRole("checkbox").check();
      for(const label of ["Start enrollment","Capture photo","Capture photo","Capture and enroll"]){
        await page.getByRole("button",{name:label,exact:true}).click();
      }
    }
    await page.waitForURL("**/dashboard");
    assert.equal(enrolled,true);
    await page.goto(base+"employee/attendance");
    if(demo){
      await page.getByRole("button",{name:"Verify sample & simulate check-in"}).click();
      await page.getByText("Simulated verification failed").waitFor();
      await page.getByRole("button",{name:"Sample B",exact:true}).click();
      await page.getByRole("combobox").selectOption("outside");
      await page.getByRole("button",{name:"Verify sample & simulate check-in"}).click();
      await page.getByText("Simulated verification failed").waitFor();
      await page.getByRole("combobox").selectOption("inside");
      await page.getByRole("button",{name:"Verify sample & simulate check-in"}).click();
    }else{
      await page.getByText("Check in with face and location").click();
      await page.getByText("Verify and check in").click();
    }
    await page.getByText("present",{exact:false}).first().waitFor();
    assert.equal(checkIn.source,demo?"demo-simulated":"camera");
    assert.deepEqual(errors,[]);
    console.log("PASS",width,demo?"fictional map, radius, simulated enrollment and checks":"private map, radius, self-enrollment and camera flow (mock API)");
    await browser.close();
    browser=undefined;
  }
} finally {
  await browser?.close();server.httpServer.close();
}
