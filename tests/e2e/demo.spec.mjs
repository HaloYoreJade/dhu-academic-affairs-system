import { test, expect } from "@playwright/test";
import { loadEnvFile } from "node:process";

loadEnvFile(".env.full-stack.example");

async function login(page, type) {
  const admin = type === "ADMIN";
  await page.goto(admin ? "/admin/" : "/");
  await page.getByLabel(admin ? "管理员账号" : "账号", { exact: true }).fill(process.env[`DEMO_${type}_USERNAME`]);
  await page.getByLabel("密码", { exact: true }).fill(process.env[`DEMO_${type}_PASSWORD`]);
  await page.getByRole("button", { name: "登录", exact: true }).click();
}

test("queries demo curriculum and checks the published schedule through the administrator UI", async ({ page }) => {
  await login(page, "ADMIN");
  await page.getByRole("button", { name: "培养方案与先修" }).click();
  await page.getByLabel("专业代码").fill("DEMO-SE");
  await page.getByLabel("入学年份").fill("2026");
  await page.getByRole("button", { name: "查询版本" }).click();
  await expect(page.getByText(/DEMO-V1 · PUBLISHED/)).toBeVisible();
  await page.getByLabel("课程代码", { exact: true }).fill("DEMO-SE-PRACTICE");
  await page.getByRole("button", { name: "查询先修" }).click();
  await expect(page.getByLabel(/先修课代码/)).toHaveValue("DEMO-SE-FOUNDATIONS");
  await page.getByRole("button", { name: "教学任务", exact: true }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "查询教学任务" }).click();
  await page.getByRole("button", { name: /DEMO-SE-PRACTICE/ }).click();
  await expect(page.getByRole("button", { name: /编辑教学班/ }).first()).toBeVisible();
  await page.getByRole("button", { name: "排课发布" }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "读取排课草稿" }).click();
  await page.getByRole("button", { name: "检查已保存草稿" }).click();
  await expect(page.getByText("此版本未发现排课冲突。")).toBeVisible();
});

test("queries the published curriculum and confirmed enrollment timetable as a student", async ({ page }) => {
  await login(page, "STUDENT");
  await page.getByRole("link", { name: "培养方案" }).click();
  await expect(page.getByText("已发布版本 DEMO-V1")).toBeVisible();
  await page.getByRole("link", { name: "周课表" }).click();
  await page.getByLabel("学期代码").fill("DEMO-2027-SPRING");
  await page.getByRole("button", { name: "查询", exact: true }).click();
  await expect(page.getByText("企业 Java 实践", { exact: true })).toBeVisible();
});
