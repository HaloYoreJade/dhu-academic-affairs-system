# 大学教务选课系统

四人小组企业 Java 课程项目，覆盖教务处管理、学生选课、教师课表、课程安排、专业教学计划和开课数据导入。

## 业务重点

- 第一次选课：提交志愿，满额后随机录取，结果与提交时间顺序无关。
- 第二次选课：非志愿实时选课，开场已有余量集中竞争，不启用延迟释放。
- 补退选：支持延迟释放和直接释放。
- 集中退课：异步处理、幂等、限流、对账和故障恢复。

## 高并发目标

以下场景分别进行 10,000 RPS 设计和压测：

1. 第二次选课开场抢余量。
2. 集中退课请求。

技术方案使用 Redis Lua 原子预占、Kafka 异步持久化、MySQL 最终事实源和对账补偿，不允许超卖或重复退课。

## 技术栈

- Java 21
- Spring Boot 3.x、Spring Modulith、Spring Security
- MySQL 8.4、Redis 7.4、Kafka 4.x
- Vue 3、TypeScript、Element Plus
- Docker Compose
- OpenTelemetry、Prometheus、Grafana

## 当前状态

当前完成的是需求、架构、数据参考、团队协作、AI 使用和贡献统计文档。应用代码和工程脚手架尚未初始化，因此当前版本不能直接运行。

GitHub Actions 将在 Maven/pnpm 工程基本成型、构建和测试命令稳定后启用；此前使用本地构建、测试和人工评审门禁。

## 成员分工

| 成员 | 主责 |
|---|---|
| A [RiceXi](https://github.com/RiceXi) | 项目负责人、仓库管理员、平台、认证、DevOps、安全 |
| B [sonetto619](https://github.com/sonetto619) | 第二次选课、集中退课、Redis、Kafka、压测、对账 |
| C [carrotxty](https://github.com/carrotxty) | 教务业务、培养方案、数据采集与导入、排课 |
| D [HaloYoreJade](https://github.com/HaloYoreJade) | 学生端、教务端、导入控制台、E2E、文档与演示 |

## 文档

- [开发计划、技术栈与任务清单](docs/development-plan.md)
- [工程与协作开发指南](docs/engineering-collaboration-guide.md)
- [任务分工与贡献统计](docs/task-division-and-statistics.md)
- [团队成员与角色](docs/team-roster.md)
- [东华大学本科教务选课系统参考分析](docs/dhu-reference-analysis.md)
- [东华大学数据源登记](docs/data-sources/dhu.md)
- [GitHub 建库与配置清单](docs/github-setup.md)
- [开发与协作入口](CONTRIBUTING.md)
- [安全策略](SECURITY.md)

## 仓库安全

公开仓库不得包含密码、Token、Cookie、个人成绩、个人课表、真实数据库导出和未授权教务数据。原始采集与标准化数据默认只保存在本地，不进入 Git。

AI 工具可以参与开发，但必须遵守数据分级、PR 披露、人工验证和禁止自动合并规则。

## 许可证

本项目使用 [MIT License](LICENSE)。
