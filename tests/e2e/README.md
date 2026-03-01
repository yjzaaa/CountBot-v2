# Skill Diff E2E 测试

本文档介绍如何使用 Playwright 对 Skill Diff Human-in-the-Loop 功能进行端到端测试。

## 测试环境要求

- Node.js 16+
- Python 3.11+
- Chrome/Chromium 浏览器

## 安装依赖

```bash
# 安装 Playwright
npm install

# 安装 Playwright 浏览器（只需执行一次）
npm run playwright:install
```

## 运行测试

### 1. 启动测试服务器

```bash
# 方法1: 使用测试脚本
python tests/e2e/test_server.py

# 方法2: 使用应用启动脚本（推荐）
python start_dev.py
# 或
python start_app.py
```

### 2. 运行测试

```bash
# 运行所有测试（无头模式）
npm run test:e2e

# 运行测试并打开 UI 界面
npm run test:e2e:ui

# 调试模式（逐步执行）
npm run test:e2e:debug

# 有头模式（可以看到浏览器）
npm run test:e2e:headed

# 运行指定测试文件
npx playwright test tests/e2e/skill-diff-simple.spec.ts --config=tests/e2e/playwright.config.ts
```

## 测试文件说明

| 文件 | 说明 |
|------|------|
| `skill-diff-simple.spec.ts` | 简化版测试，使用模拟数据，不依赖完整后端 |
| `skill-diff.spec.ts` | 完整测试，需要后端 WebSocket 集成 |
| `playwright.config.ts` | Playwright 配置文件 |
| `test_server.py` | 测试服务器启动脚本 |

## 测试场景

### 场景1: 修改技能并确认变更
1. 导航到技能库页面
2. 编辑 cost_allocation 技能
3. 修改内容并保存
4. 在 Diff 弹窗中点击"确认"
5. 验证变更已保存

### 场景2: 修改技能并拒绝变更
1. 导航到技能库页面
2. 编辑 cost_allocation 技能
3. 修改内容并保存
4. 在 Diff 弹窗中点击"拒绝"
5. 验证变更未保存

### 场景3: 修改技能并编辑后确认
1. 导航到技能库页面
2. 编辑 cost_allocation 技能
3. 修改内容并保存
4. 在 Diff 弹窗中点击"编辑"
5. 在编辑器中修改内容
6. 点击"保存并确认"
7. 验证最终内容包含用户编辑

### 场景4: 验证 Diff 内容对比显示
1. 打开 Diff 弹窗
2. 验证左侧面板显示旧内容
3. 验证右侧面板显示新内容
4. 验证新增内容被正确标记

### 场景5: 验证备份文件生成
1. 修改技能并确认
2. 验证备份文件已生成
3. 验证备份内容与原内容一致

## 调试技巧

### 1. 查看测试报告

```bash
# 运行测试后生成 HTML 报告
npx playwright show-report
```

### 2. 截图和视频

测试失败时会自动保存截图和视频：
- 截图: `test-results/screenshots/`
- 视频: `test-results/videos/`

### 3. 跟踪记录

在 `playwright.config.ts` 中启用跟踪：
```typescript
use: {
  trace: 'on', // 记录所有测试
}
```

查看跟踪：
```bash
npx playwright show-trace test-results/trace.zip
```

### 4. 开发者工具

```typescript
// 在测试代码中暂停
await page.pause()

// 或调试模式运行
npm run test:e2e:debug
```

## 常见问题

### Q: WebSocket 连接失败
A: 确保后端服务器已启动，并且 WebSocket 端点 `/ws/skill-diff` 可访问

### Q: 测试超时
A: 增加超时时间：
```typescript
// playwright.config.ts
export default defineConfig({
  timeout: 60000, // 60秒
})
```

### Q: 找不到元素
A: 检查 `data-testid` 属性是否正确设置，或等待时间是否足够

## 编写新测试

参考示例：

```typescript
import { test, expect } from '@playwright/test'

test('我的测试', async ({ page }) => {
  // 1. 导航到页面
  await page.goto('/skills')
  
  // 2. 执行操作
  await page.click('[data-testid="edit-skill-btn"]')
  
  // 3. 验证结果
  await expect(page.locator('.skill-diff-modal')).toBeVisible()
})
```

## 持续集成

在 CI 环境中运行测试：

```yaml
# .github/workflows/e2e.yml
- name: Run E2E tests
  run: |
    npm ci
    npx playwright install chromium
    npm run test:e2e
```
