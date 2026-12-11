# T20 浏览器验收、故障演练与答辩操作

以下步骤仅使用本地 T24 合成数据。每次只暂停一个依赖，完成恢复与对账后再开始下一个场景。

## 浏览器验收

- 已安装依赖后用 `pnpm exec playwright install chromium` 准备浏览器。
- 在一个终端运行 `pnpm dev:student`。另一个终端运行 `pnpm exec playwright test`，用受控 HTTP 响应测试故障反馈、刷新令牌、重复点击、整数精度和窄屏课表。
- 全栈模式先运行 `pnpm demo:up` 和 `pnpm demo:smoke`，再在 PowerShell 中设置 `$env:E2E_MODE = "demo"`，运行 `pnpm exec playwright test`。该模式验证合成环境的管理员登录与教务查询、学生登录、培养方案和已确认选课的课表。以 `E2E_BASE_URL` 覆盖非默认网关地址。浏览器测试和实际 Redis/Kafka/MySQL 故障记录应分别验收。
- 首次志愿提交和录取结果需另行启用、准备并发布首次选课批次。T24 默认启动配置和 smoke 脚本只准备第二轮示例。准备见 [首次录取与发布](first-round-allocation.md)。

## 故障注入

```powershell
function Invoke-DemoCompose {
    docker compose --env-file .env.full-stack.example -f infra/compose/docker-compose.full.yml @args
}
Invoke-DemoCompose ps
```

| 场景 | 操作 | 观察与恢复 |
| --- | --- | --- |
| Redis 不可用 | `Invoke-DemoCompose stop redis`，提交新实时请求 | 记录错误码、追踪号与原请求状态。用 `Invoke-DemoCompose start redis` 恢复，使用同一幂等键重试原操作。 |
| Kafka 不可用 | `Invoke-DemoCompose stop kafka`，提交新实时请求 | 记录暂不可用、处理中等实际状态。如已获得请求号，恢复 Kafka 后优先查原请求并核对状态是否推进。 |
| MySQL 不可用 | `Invoke-DemoCompose stop mysql`，查询培养方案和选课状态 | 记录页面实际响应。恢复 MySQL 后等待健康检查，核对请求状态、课表和班级容量。 |
| 服务重启 | `Invoke-DemoCompose restart enrollment-service` | 保留已记录的请求编号。恢复后读取同一请求并核对落库结果。 |

依赖恢复后，若应用仍不健康，先记录状态，再重启受影响的应用。`demo:smoke` 会重建 Redis 演示快照，故障演练尚在跟踪原请求时先保留现场。记录提交 SHA、场景、失败和恢复时间、HTTP 或页面状态、合成请求编号及最终业务结果。

## 答辩操作顺序

1. 管理员查看合成培养方案、先修规则和教学班版本，检查并发布测试学期排课。
2. 学生查询培养方案与课程安排。已准备首次批次时展示志愿和录取结果，再演示实时选课、候补及退课。
3. 区分受理、确认、拒绝和待对账，核对周课表与班级容量。
4. 展示一项故障的页面反馈、恢复动作和恢复后原请求的最终状态。

当前文档提供可执行步骤。实际全栈通过记录需由运行结果补充，禁止把浏览器拦截的 HTTP 响应计作真实故障演练证据。
