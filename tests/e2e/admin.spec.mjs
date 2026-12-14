import { expect, test } from "@playwright/test";

async function login(page) {
  await page.route("**/api/v1/auth/login", route => route.fulfill({ json: {
    code: "OK",
    data: {
      accessToken: "fixture-admin-access",
      refreshToken: "fixture-admin-refresh",
      user: { authorities: ["ROLE_ADMIN", "academic:write"] }
    }
  } }));
  await page.route("**/api/v1/admin/academic/terms?*", route => route.fulfill({ json: {
    code: "OK", data: { items: [], page: 1, size: 20, total: 0 }
  } }));
  await page.goto("/");
  await page.getByLabel("管理员账号").fill("fixture-admin");
  await page.getByLabel("密码", { exact: true }).fill("synthetic");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByText("没有匹配的记录。")).toBeVisible();
  await page.getByRole("button", { name: "导入控制台" }).click();
  await page.getByLabel("目录 JSON").fill("{}");
}

test("explains a gateway 413 without offering to save a failed preview", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page);
  await page.route("**/api/v1/admin/academic/catalog/batches/preview", route => route.fulfill({
    status: 413, contentType: "text/html", body: "<h1>413 Request Entity Too Large</h1>"
  }));
  await page.getByRole("button", { name: "预览差异" }).click();
  await expect(page.getByRole("alert")).toHaveText("请求体超过网关限制，请拆分批次。");
  await expect(page.getByRole("button", { name: "保存批次" })).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  if (process.env.E2E_CAPTURE === "1") {
    await page.screenshot({ path: testInfo.outputPath("admin-gateway-413.png"), fullPage: true, animations: "disabled" });
  }
});

test("preserves the expired-session explanation when returning from the catalog to sign-in", async ({ page }) => {
  await login(page);
  await page.route("**/api/v1/admin/academic/catalog/batches/preview", route => route.fulfill({
    status: 401, json: { code: "AUTH_401", message: "会话过期", data: null }
  }));
  await page.getByRole("button", { name: "预览差异" }).click();
  await expect(page.getByLabel("管理员账号")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveText("登录已失效，请重新登录。");
});
