# T20 浏览器验收、故障演练与答辩操作

以下步骤使用隔离的 T24 合成数据。每次只暂停一个依赖，完成恢复与对账后再开始下一个场景。

## 浏览器验收

- 已安装依赖后用 `pnpm exec playwright install chromium` 准备浏览器。
- 在一个终端运行 `pnpm dev:student`。另一个终端运行 `pnpm exec playwright test`，用受控 HTTP 响应测试故障反馈、刷新令牌、重复点击、整数精度和窄屏课表。
- 用全新的演示数据卷运行 `pnpm demo:up`，然后运行 `python scripts/full-stack-smoke.py --seed-e2e`，初始化一个可选教学班和一个满额班。设置 `$env:E2E_MODE = "demo"` 后运行 `pnpm exec playwright test`。用例经网关使用真实 API，会修改合成学期的教学班容量并发布新的课表版本。学生场景覆盖满额、候补加入和取消、实时选课、退课、原请求状态及课表变化。用 `E2E_BASE_URL` 覆盖网关地址。完整 smoke 仍可在独立的干净演示环境用 `pnpm demo:smoke` 执行。
- CI 的浏览器任务会启动首次选课的 Compose 扩展，并生成仅供该任务使用的 TLS 证书。管理员浏览器用例先编辑教学班并发布排课，脚本再通过项目原有导入器建立合成轮次和资格快照。浏览器提交志愿并先读取待发布结果。合成轮次截止并冻结后，测试调用抽签和发布接口，再由学生页面确认录取并检查等待提示已清除。批次发布和复核见 [首次录取与发布](first-round-allocation.md)。
- 浏览器测试与 Redis、Kafka、MySQL 故障演练应分别记录证据。

## 故障注入

在干净的本地 T24 环境运行 `pnpm demo:up`，再运行 `python scripts/full-stack-smoke.py --fault-drills`。脚本先确认合成学生已选中课程，随后逐个停止和恢复依赖。Kafka 恢复后用原幂等键重放退课，再验证 MySQL 恢复后的培养方案和服务重启后的同一退课请求。终端输出可见响应、追踪号和恢复后的合成请求号。GitHub 上为 T20 PR 添加 `run-full-stack-smoke` 可以执行同一套脚本。浏览器用例可通过 `run-browser-e2e` 单独运行。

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
2. 打开导入控制台，用重复课程展示错误清单。修正后保存第一批次，再以第一批次为基线预览学分变更并保存第二批次。打开第二批次查看来源版本，点击“回滚批次”，再点击“确认回滚”。确认第二批次仍可读取且标记为已回滚，从结果中打开恢复为当前批次的第一批次，核对原学分。
3. 教师登录查看自己的周课表并切换周次。教务用合成课表重新发布一次教室调整后，重新查询该周，核对“调整后的安排”和“上一版本的原安排”。学生展示首轮志愿、待发布状态和已发布结果，再演示实时选课、候补及退课。
4. 核对受理、确认、拒绝和待对账的页面提示。展示一项故障的恢复动作及恢复后原请求的最终状态。

## 实际演练记录

2026 年 12 月 12 日，GitHub Actions 在两套独立的 Compose 环境分别执行浏览器测试及停服恢复。验证分支的 [全栈运行记录](https://github.com/HaloYoreJade/dhu-academic-affairs-system/actions/runs/48928474927) 显示真实全栈 Playwright 5 项、受控浏览器用例 8 项及后端集成测试 64 项通过。管理员通过浏览器预览并发布了培养方案和学期排课。学生通过浏览器核对了抽签发布前后的首次志愿状态，完成了满额班候补和实时选退课。教师账号通过浏览器建立并绑定合成教师档案后，查询了连续两周的授课安排。教务导入用例通过重复课程检查、差异预览、来源版本查询和更正批次保存。桌面与窄屏用例检查了学生课表和教务周课表的横向溢出。

课程目录回滚加入后，真实 MySQL 环境的 Playwright 用例确认了取消与确认回滚、恢复上一有效批次、查询已回滚批次和 390 像素宽布局。该次运行通过 5 项全栈浏览器测试、8 项受控浏览器测试和 69 项后端集成测试，其中 5 项覆盖目录接口。Redis、Kafka、MySQL 和选课服务重启演练均通过。[回滚验收记录](https://github.com/HaloYoreJade/dhu-academic-affairs-system/actions/runs/48933397510)

课表调整验收重新发布了合成教学班的教室。Playwright 在教师周课表中核对了同一周的原教室和新教室，以及 390 像素宽布局。集成测试另外核对了学生和教师读取相同调整、未关联班级看不到调整、未改动周次保持空差异。[课表调整验收](https://github.com/HaloYoreJade/dhu-academic-affairs-system/actions/runs/48978937678)

| 场景 | 停止后观测 | 恢复验证 |
| --- | --- | --- |
| Redis | 退课 HTTP 503，原选课仍为 `CONFIRMED` | 原请求可继续查询 |
| Kafka | 退课 HTTP 503 | 使用原幂等键重放，返回同一请求编号，状态最终为 `CONFIRMED` |
| MySQL | 查询培养方案收到 HTTP 500 或网关 HTTP 504 | 恢复后再次返回同一已发布培养方案 |
| 选课服务重启 | 进程完成重启 | 仍能读取同一退课结果，个人课表已移除相应教学班 |

受控 HTTP 响应的浏览器用例独立于上述实际演练。
