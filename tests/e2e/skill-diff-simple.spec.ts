/**
 * Skill Diff Human-in-the-Loop 简化版 E2E 测试
 * 
 * 这个测试版本使用模拟数据，不依赖完整的后端 WebSocket 集成
 * 主要测试前端 UI 的交互逻辑
 */

import { test, expect, Page } from '@playwright/test'

// 模拟 Skill Diff 数据
const MOCK_DIFF_DATA = {
  requestId: 'test-request-123',
  skillName: 'cost_allocation',
  skillPath: '/skills/cost_allocation.md',
  oldContent: `# Cost Allocation Skill

## Description
Cost allocation and analysis skill.

## Capabilities
- Allocate costs
- Generate reports
`,
  newContent: `# Cost Allocation Skill

## Description
Cost allocation and analysis skill.

## Capabilities
- Allocate costs
- Generate reports
- Predict future costs

## Tools
- cost_allocation.py
`,
  timestamp: Date.now() / 1000,
  author: 'system'
}

test.describe('Skill Diff UI 测试', () => {
  test.beforeEach(async ({ page }) => {
    // 访问首页
    await page.goto('/')
    await page.waitForLoadState('networkidle')
    
    // 如果需要登录
    if (page.url().includes('/login')) {
      await page.fill('[name="username"]', 'admin')
      await page.fill('[name="password"]', 'password')
      await page.click('button[type="submit"]')
      await page.waitForURL('/', { timeout: 10000 })
    }
  })

  test('Diff 弹窗 UI 元素检查', async ({ page }) => {
    // 注入模拟数据并打开弹窗
    await page.evaluate((data) => {
      // 触发 Skill Diff 弹窗
      const event = new CustomEvent('test:show-skill-diff', { detail: data })
      window.dispatchEvent(event)
    }, MOCK_DIFF_DATA)
    
    // 等待弹窗出现
    await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 5000 })
    
    // 验证弹窗标题
    const title = await page.locator('.header-title h3').textContent()
    expect(title).toContain('变更确认')
    
    // 验证技能名称
    const skillName = await page.locator('.modal-info .info-value').first().textContent()
    expect(skillName).toBe('cost_allocation')
    
    // 验证左右面板都存在
    await expect(page.locator('.diff-panel--old')).toBeVisible()
    await expect(page.locator('.diff-panel--new')).toBeVisible()
    
    // 验证操作按钮
    await expect(page.locator('[data-testid="reject-btn"]')).toBeVisible()
    await expect(page.locator('[data-testid="edit-btn"]')).toBeVisible()
    await expect(page.locator('[data-testid="confirm-btn"]')).toBeVisible()
    
    // 关闭弹窗
    await page.locator('[data-testid="reject-btn"]').click()
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
  })

  test('编辑模式切换', async ({ page }) => {
    // 打开弹窗
    await page.evaluate((data) => {
      const event = new CustomEvent('test:show-skill-diff', { detail: data })
      window.dispatchEvent(event)
    }, MOCK_DIFF_DATA)
    
    await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 5000 })
    
    // 点击编辑按钮
    await page.locator('[data-testid="edit-btn"]').click()
    
    // 验证进入编辑模式
    await expect(page.locator('.diff-editor')).toBeVisible({ timeout: 5000 })
    
    // 验证编辑模式下的按钮
    await expect(page.locator('[data-testid="cancel-edit-btn"]')).toBeVisible()
    await expect(page.locator('[data-testid="save-confirm-btn"]')).toBeVisible()
    
    // 点击取消编辑
    await page.locator('[data-testid="cancel-edit-btn"]').click()
    
    // 验证回到查看模式
    await expect(page.locator('.diff-viewer')).toBeVisible()
    
    // 关闭弹窗
    await page.locator('[data-testid="reject-btn"]').click()
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
  })

  test('编辑器内容修改', async ({ page }) => {
    const editedText = 'User edited content'
    
    // 打开弹窗并进入编辑模式
    await page.evaluate((data) => {
      const event = new CustomEvent('test:show-skill-diff', { detail: data })
      window.dispatchEvent(event)
    }, MOCK_DIFF_DATA)
    
    await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 5000 })
    await page.locator('[data-testid="edit-btn"]').click()
    await page.waitForSelector('.diff-editor', { state: 'visible', timeout: 5000 })
    
    // 在编辑器中输入内容
    const editor = page.locator('.diff-editor textarea')
    await editor.fill(editedText)
    
    // 验证内容已更新
    const content = await editor.inputValue()
    expect(content).toBe(editedText)
    
    // 关闭弹窗
    await page.locator('[data-testid="cancel-edit-btn"]').click()
    await page.locator('[data-testid="reject-btn"]').click()
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
  })

  test('Diff 内容对比显示', async ({ page }) => {
    // 打开弹窗
    await page.evaluate((data) => {
      const event = new CustomEvent('test:show-skill-diff', { detail: data })
      window.dispatchEvent(event)
    }, MOCK_DIFF_DATA)
    
    await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 5000 })
    
    // 验证左侧面板（旧内容）
    const oldPanel = page.locator('.diff-panel--old')
    await expect(oldPanel).toContainText('Cost Allocation Skill')
    await expect(oldPanel).toContainText('Allocate costs')
    
    // 验证右侧面板（新内容）
    const newPanel = page.locator('.diff-panel--new')
    await expect(newPanel).toContainText('Cost Allocation Skill')
    await expect(newPanel).toContainText('Predict future costs')
    await expect(newPanel).toContainText('cost_allocation.py')
    
    // 关闭弹窗
    await page.locator('[data-testid="reject-btn"]').click()
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
  })
})

test.describe('技能库页面导航', () => {
  test('导航到技能库页面', async ({ page }) => {
    await page.goto('/')
    await page.waitForLoadState('networkidle')
    
    // 点击技能库导航
    const skillsLink = page.locator('a[href="/skills"], [data-testid="nav-skills"]').first()
    if (await skillsLink.isVisible().catch(() => false)) {
      await skillsLink.click()
    } else {
      await page.goto('/skills')
    }
    
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    // 验证页面标题
    const title = await page.title()
    expect(title.toLowerCase()).toContain('skill')
    
    // 验证技能列表存在
    await expect(page.locator('.skills-library, .skill-card').first()).toBeVisible({ timeout: 5000 })
  })

  test('技能卡片显示', async ({ page }) => {
    await page.goto('/skills')
    await page.waitForLoadState('networkidle')
    
    // 查找 cost_allocation 技能卡片
    const skillCards = page.locator('.skill-card')
    const count = await skillCards.count()
    
    if (count > 0) {
      // 验证卡片包含必要信息
      const firstCard = skillCards.first()
      await expect(firstCard.locator('.skill-name, h3, .title').first()).toBeVisible()
    }
  })
})

test.describe('响应式布局测试', () => {
  test('移动端弹窗全屏显示', async ({ page }) => {
    // 设置移动端视口
    await page.setViewportSize({ width: 375, height: 667 })
    
    // 打开弹窗
    await page.goto('/')
    await page.evaluate((data) => {
      const event = new CustomEvent('test:show-skill-diff', { detail: data })
      window.dispatchEvent(event)
    }, MOCK_DIFF_DATA)
    
    await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 5000 })
    
    // 验证弹窗占满屏幕
    const modal = page.locator('.modal-container')
    const box = await modal.boundingBox()
    
    if (box) {
      expect(box.width).toBeGreaterThanOrEqual(375)
      expect(box.height).toBeGreaterThanOrEqual(600)
    }
  })
})
