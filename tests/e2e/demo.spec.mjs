import { test, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import { loadEnvFile } from "node:process";

loadEnvFile(process.env.COMPOSE_ENV_FILE || ".env.full-stack.example");

async function login(page, type) {
  const admin = type === "ADMIN";
  await page.goto(admin ? "/admin/" : "/");
  await page.getByLabel(admin ? "管理员账号" : "账号", { exact: true }).fill(process.env[`DEMO_${type}_USERNAME`]);
  await page.getByLabel("密码", { exact: true }).fill(process.env[`DEMO_${type}_PASSWORD`]);
  await page.getByRole("button", { name: "登录", exact: true }).click();
}

test("edits demo prerequisites and a teaching class, then checks and publishes a schedule", async ({ page }) => {
  await login(page, "ADMIN");
  await page.getByRole("button", { name: "培养方案与先修" }).click();
  await page.getByLabel("专业代码").fill("DEMO-SE");
  await page.getByLabel("入学年份").fill("2026");
  await page.getByRole("button", { name: "查询版本" }).click();
  await expect(page.getByText(/DEMO-V1 · PUBLISHED/)).toBeVisible();

  const planDraft = {
    gradeYear: 2026, majorCode: "DEMO-SE", planVersion: "DEMO-E2E-V2",
    courses: [
      { courseCode: "DEMO-SE-FOUNDATIONS", courseName: "Software Engineering Foundations", credits: 2, suggestedTerm: "1A" },
      { courseCode: "DEMO-SE-PRACTICE", courseName: "Enterprise Java Practice", credits: 3, suggestedTerm: "1B" }
    ]
  };
  const contentHash = createHash("sha256").update(JSON.stringify(planDraft)).digest("hex");
  const source = {
    sourceId: "manual-csv", sourceUrl: `urn:dhu:manual-csv:${contentHash}`,
    contentHash, fetchedAt: "2026-12-08T00:00:00Z", parserVersion: "demo-playwright-1", rawFileId: "demo/e2e-plan.json"
  };
  await page.getByLabel("培养方案草稿 JSON").fill(JSON.stringify({ ...planDraft, source }));
  await page.getByRole("button", { name: "预览草稿" }).click();
  await expect(page.getByRole("button", { name: "登记草稿" })).toBeEnabled();
  await page.getByRole("button", { name: "登记草稿" }).click();
  await expect(page.getByText(/草稿已登记/)).toBeVisible();
  await page.getByRole("button", { name: "查询版本" }).click();
  await page.getByRole("listitem").filter({ hasText: "DEMO-E2E-V2 · DRAFT" })
    .getByRole("button", { name: "发布此版本" }).click();
  await expect(page.getByText(/DEMO-E2E-V2 · PUBLISHED/)).toBeVisible();

  await page.getByLabel("课程代码", { exact: true }).fill("DEMO-SE-PRACTICE");
  await page.getByRole("button", { name: "查询先修" }).click();
  await expect(page.getByLabel(/先修课代码/)).toHaveValue("DEMO-SE-FOUNDATIONS");
  await page.getByLabel(/先修课代码/).fill("");
  await page.getByRole("button", { name: "保存先修配置" }).click();
  await expect(page.getByText("先修规则已保存。")).toBeVisible();
  await page.getByLabel(/先修课代码/).fill("DEMO-SE-FOUNDATIONS");
  await page.getByRole("button", { name: "保存先修配置" }).click();
  await expect(page.getByText("先修规则已保存。")).toBeVisible();
  await page.getByRole("button", { name: "教学任务", exact: true }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "查询教学任务" }).click();
  await page.getByRole("button", { name: /DEMO-SE-PRACTICE/ }).click();
  const openClass = page.getByRole("listitem").filter({ hasText: "容量 10" });
  await openClass.getByRole("button", { name: /编辑教学班/ }).click();
  await page.getByLabel("容量", { exact: true }).fill("11");
  await page.getByRole("button", { name: "保存教学班" }).click();
  await expect(page.getByText("教学班已保存。")).toBeVisible();
  const changedClass = page.getByRole("listitem").filter({ hasText: "容量 11" });
  await expect(changedClass).toBeVisible();
  await changedClass.getByRole("button", { name: /编辑教学班/ }).click();
  await page.getByLabel("容量", { exact: true }).fill("10");
  await page.getByRole("button", { name: "保存教学班" }).click();
  await expect(openClass).toBeVisible();
  await page.getByRole("button", { name: "排课发布" }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "读取排课草稿" }).click();
  const schedule = page.getByLabel("排课计划 JSON");
  const plan = JSON.parse(await schedule.inputValue());
  plan.rooms[0].capacity += 1;
  await schedule.fill(JSON.stringify(plan, null, 2));
  await page.getByRole("button", { name: "保存排课草稿" }).click();
  await expect(page.getByText("排课草稿已保存。")).toBeVisible();
  await page.getByRole("button", { name: "检查已保存草稿" }).click();
  await expect(page.getByText("此版本未发现排课冲突。")).toBeVisible();
  await page.getByRole("button", { name: "发布已保存草稿" }).click();
  await expect(page.getByText(/已发布课表版本/)).toBeVisible();
  await page.getByRole("button", { name: "查询周课表" }).click();
  const publishedClasses = page.getByRole("region", { name: "教务周课表" })
    .getByRole("listitem").filter({ hasText: "DEMO-ROOM-A" });
  await expect(publishedClasses).toHaveCount(2);
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    expect(await page.locator("body").evaluate(body => body.scrollWidth <= body.clientWidth)).toBe(true);
  }
});


async function chooseSection(page, selectionNo) {
  await page.getByRole("link", { name: "开课查询" }).click();
  await page.getByRole("combobox", { name: /学期/ }).selectOption("DEMO-2027-SPRING");
  await page.getByLabel("课程名称或编号").fill("DEMO-SE-PRACTICE");
  await page.getByRole("button", { name: "查询开课" }).click();
  await page.getByRole("button", { name: "Enterprise Java Practice" }).click();
  await page.getByRole("listitem").filter({ hasText: selectionNo })
    .getByRole("link", { name: "前往实时选课" }).click();
  await page.getByLabel("已配置轮次").selectOption("1");
  await expect(page.getByLabel("轮次编号")).toHaveValue("1");
}

async function awaitConfirmation(page) {
  const status = page.getByRole("button", { name: "查询请求状态" });
  await expect(page.getByLabel("请求编号")).not.toHaveValue("");
  await expect(async () => {
    await status.click();
    await expect(page.getByText("已确认（CONFIRMED）")).toBeVisible({ timeout: 700 });
  }).toPass({ timeout: 15_000, intervals: [600, 1200, 2000] });
}

async function readTimetable(page) {
  await page.getByRole("link", { name: "周课表" }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "查询", exact: true }).click();
}

test("uses the live catalog, waitlist, registration, withdrawal and timetable as a student", async ({ page }) => {
  await login(page, "STUDENT");
  await page.getByRole("link", { name: "培养方案" }).click();
  await expect(page.getByText("已发布版本 DEMO-E2E-V2")).toBeVisible();
  await chooseSection(page, "000002");
  await page.getByRole("button", { name: "实时选课", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText(/满|名额/);
  await page.getByRole("button", { name: "加入候补", exact: true }).click();
  await awaitConfirmation(page);
  await page.getByRole("button", { name: "查询候补状态" }).click();
  await expect(page.getByText("当前已加入候补。")).toBeVisible();
  await page.getByRole("button", { name: "取消候补", exact: true }).click();
  await awaitConfirmation(page);
  await page.getByRole("button", { name: "查询候补状态" }).click();
  await expect(page.getByText("当前未加入候补。")).toBeVisible();

  await chooseSection(page, "000001");
  const enrollment = page.getByLabel("选课记录编号");
  await page.getByRole("button", { name: "实时选课", exact: true }).click();
  await awaitConfirmation(page);
  await expect(enrollment).not.toHaveValue("");
  const enrollmentId = await enrollment.inputValue();
  await readTimetable(page);
  await expect(page.getByText("Enterprise Java Practice", { exact: true })).toBeVisible();

  await chooseSection(page, "000001");
  await enrollment.fill(enrollmentId);
  await page.getByRole("button", { name: "退课", exact: true }).click();
  await awaitConfirmation(page);
  await readTimetable(page);
  await expect(page.getByText(/发布版/)).toBeVisible();
  await expect(page.getByText("Enterprise Java Practice", { exact: true })).toHaveCount(0);
});

test("submits a first-round intent and queries its results in the live stack", async ({ page }) => {
  const roundId = process.env.E2E_FIRST_ROUND_ID;
  const classId = process.env.E2E_FIRST_ROUND_CLASS_ID;
  test.skip(!roundId || !classId, "Supply an open first-round window and an eligible synthetic section.");
  await login(page, "STUDENT");
  await page.getByRole("link", { name: /第一次/ }).click();
  await page.getByLabel("已配置轮次").selectOption(roundId);
  await expect(page.getByLabel("轮次编号")).toHaveValue(roundId);
  await page.getByLabel("教学班编号").fill(classId);
  await page.getByRole("button", { name: "提交志愿" }).click();
  await expect(page.getByText("志愿已提交，等待结果发布")).toBeVisible();
  await page.getByRole("button", { name: "查询录取结果" }).click();
  await expect(page.getByText("录取结果尚未发布。")).toBeVisible();
});
