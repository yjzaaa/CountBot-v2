/**
 * Skill Diff Human-in-the-Loop E2E 测试
 * 
 * 测试场景:
 * 1. 用户访问技能编辑页面
 * 2. 修改 cost_allocation 技能内容
 * 3. 保存时触发 Human-in-the-Loop 流程
 * 4. 验证 Diff 弹窗显示
 * 5. 测试三种操作: 确认 / 拒绝 / 编辑
 */

import { test, expect, Page } from '@playwright/test'

// 测试数据
const TEST_SKILL = {
  name: 'cost_allocation',
  originalContent: `# Cost Allocation Skill

## Description
Cost allocation and analysis skill for financial data.

## Capabilities
- Allocate costs across departments
- Generate cost reports
- Analyze spending patterns
`,
  modifiedContent: `# Cost Allocation Skill

## Description
Cost allocation and analysis skill for financial data.

## Capabilities
- Allocate costs across departments
- Generate cost reports
- Analyze spending patterns
- **NEW: Predict future costs using AI**

## Tools
- cost_allocation.py
`,
}

// 辅助函数：等待 WebSocket 连接
async function waitForWebSocket(page: Page): Promise<void> {
  await page.waitForFunction(() => {
    return (window as any).__SKILL_DIFF_WS_CONNECTED === true
  }, { timeout: 10000 })
}

// 辅助函数：等待 Diff 弹窗出现
async function waitForDiffModal(page: Page): Promise<void> {
  await page.waitForSelector('.skill-diff-modal', { state: 'visible', timeout: 10000 })
}

// 辅助函数：获取 Diff 弹窗内容
async function getDiffModalContent(page: Page) {
  const modal = page.locator('.skill-diff-modal')
  return {
    title: await modal.locator('.header-title h3').textContent(),
    skillName: await modal.locator('.modal-info .info-value').first().textContent(),
    oldContent: await modal.locator('.diff-panel--old .diff-content').textContent(),
    newContent: await modal.locator('.diff-panel--new .diff-content').textContent(),
  }
}

test.describe('Skill Diff Human-in-the-Loop', () => {
  test.beforeEach(async ({ page }) => {
    // 访问首页并登录（如果需要）
    await page.goto('/')
    
    // 等待页面加载完成
    await page.waitForLoadState('networkidle')
    
    // 如果跳转到登录页，进行登录
    if (page.url().includes('/login')) {
      await page.fill('[name="username"]', 'admin')
      await page.fill('[name="password"]', 'password')
      await page.click('button[type="submit"]')
      await page.waitForURL('/', { timeout: 10000 })
    }
    
    // 注入 WebSocket 连接状态标记
    await page.evaluate(() => {
      (window as any).__SKILL_DIFF_WS_CONNECTED = false
    })
  })

  test('场景1: 修改技能并确认变更', async ({ page }) => {
    // 1. 导航到技能库页面
    await page.click('[data-testid="sidebar-skills"]', { timeout: 5000 }).catch(async () => {
      // 如果找不到，尝试通过菜单导航
      await page.goto('/skills')
    })
    
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    // 2. 找到 cost_allocation 技能并点击编辑
    const skillCard = page.locator('.skill-card', { hasText: TEST_SKILL.name })
    await expect(skillCard).toBeVisible({ timeout: 5000 })
    
    // 点击编辑按钮
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    
    // 3. 等待编辑器加载
    await page.waitForSelector('.skill-editor', { state: 'visible', timeout: 10000 })
    
    // 4. 清除原有内容并输入新内容
    const editor = page.locator('.skill-editor textarea')
    await editor.fill(TEST_SKILL.modifiedContent)
    
    // 5. 点击保存，触发 Human-in-the-Loop
    await page.click('[data-testid="save-skill-btn"]')
    
    // 6. 等待 Diff 弹窗出现
    await waitForDiffModal(page)
    
    // 7. 验证弹窗内容
    const modalContent = await getDiffModalContent(page)
    expect(modalContent.title).toContain('变更确认')
    expect(modalContent.skillName).toBe(TEST_SKILL.name)
    expect(modalContent.oldContent).toContain('Cost Allocation Skill')
    expect(modalContent.newContent).toContain('NEW: Predict future costs')
    
    // 8. 点击确认按钮
    await page.click('.diff-actions button:has-text("确认")')
    
    // 9. 验证弹窗关闭
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
    
    // 10. 验证保存成功提示
    await expect(page.locator('.toast--success')).toContainText('更新成功', { timeout: 5000 })
    
    console.log('✅ 场景1测试通过: 修改技能并确认变更')
  })

  test('场景2: 修改技能并拒绝变更', async ({ page }) => {
    // 1. 导航到技能库
    await page.goto('/skills')
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    // 2. 编辑 cost_allocation 技能
    const skillCard = page.locator('.skill-card', { hasText: TEST_SKILL.name })
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    
    // 3. 修改内容
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    const editor = page.locator('.skill-editor textarea')
    await editor.fill(TEST_SKILL.modifiedContent)
    
    // 4. 保存
    await page.click('[data-testid="save-skill-btn"]')
    
    // 5. 等待 Diff 弹窗
    await waitForDiffModal(page)
    
    // 6. 点击拒绝按钮
    await page.click('.diff-actions button:has-text("拒绝")')
    
    // 7. 验证弹窗关闭
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
    
    // 8. 验证拒绝提示
    await expect(page.locator('.toast--warning')).toContainText('已拒绝', { timeout: 5000 })
    
    // 9. 验证内容未被修改（重新打开编辑器检查）
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    const currentContent = await page.locator('.skill-editor textarea').inputValue()
    expect(currentContent).not.toContain('NEW: Predict future costs')
    
    console.log('✅ 场景2测试通过: 修改技能并拒绝变更')
  })

  test('场景3: 修改技能并编辑后确认', async ({ page }) => {
    const editedContent = TEST_SKILL.modifiedContent + '\n\n## Notes\nEdited by user'
    
    // 1. 导航到技能库
    await page.goto('/skills')
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    // 2. 编辑 cost_allocation 技能
    const skillCard = page.locator('.skill-card', { hasText: TEST_SKILL.name })
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    
    // 3. 修改内容
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    const editor = page.locator('.skill-editor textarea')
    await editor.fill(TEST_SKILL.modifiedContent)
    
    // 4. 保存
    await page.click('[data-testid="save-skill-btn"]')
    
    // 5. 等待 Diff 弹窗
    await waitForDiffModal(page)
    
    // 6. 点击编辑按钮
    await page.click('.diff-actions button:has-text("编辑")')
    
    // 7. 等待进入编辑模式
    await page.waitForSelector('.diff-editor', { state: 'visible', timeout: 5000 })
    
    // 8. 在编辑器中修改内容
    const diffEditor = page.locator('.diff-editor textarea')
    await diffEditor.fill(editedContent)
    
    // 9. 点击保存并确认
    await page.click('.diff-actions button:has-text("保存并确认")')
    
    // 10. 验证弹窗关闭
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
    
    // 11. 验证保存成功
    await expect(page.locator('.toast--success')).toContainText('更新成功', { timeout: 5000 })
    
    // 12. 验证最终内容包含用户编辑的部分
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    const finalContent = await page.locator('.skill-editor textarea').inputValue()
    expect(finalContent).toContain('Edited by user')
    
    console.log('✅ 场景3测试通过: 修改技能并编辑后确认')
  })

  test('场景4: 验证 Diff 弹窗显示正确差异', async ({ page }) => {
    // 1. 导航到技能库
    await page.goto('/skills')
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    // 2. 编辑 cost_allocation 技能
    const skillCard = page.locator('.skill-card', { hasText: TEST_SKILL.name })
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    
    // 3. 修改内容
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    await page.locator('.skill-editor textarea').fill(TEST_SKILL.modifiedContent)
    
    // 4. 保存
    await page.click('[data-testid="save-skill-btn"]')
    
    // 5. 等待 Diff 弹窗
    await waitForDiffModal(page)
    
    // 6. 验证左右面板内容
    const oldPanel = page.locator('.diff-panel--old')
    const newPanel = page.locator('.diff-panel--new')
    
    // 左侧面板显示旧内容
    await expect(oldPanel).toContainText('Cost Allocation Skill')
    await expect(oldPanel).not.toContainText('NEW: Predict future costs')
    
    // 右侧面板显示新内容
    await expect(newPanel).toContainText('Cost Allocation Skill')
    await expect(newPanel).toContainText('NEW: Predict future costs')
    await expect(newPanel).toContainText('Tools')
    
    // 7. 验证变更计数
    await expect(newPanel.locator('.diff-badge')).toContainText('changes')
    
    // 8. 关闭弹窗
    await page.click('.diff-actions button:has-text("拒绝")')
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
    
    console.log('✅ 场景4测试通过: 验证 Diff 弹窗显示正确差异')
  })

  test('场景5: 测试备份文件生成', async ({ page, request }) => {
    // 1. 获取原始内容（通过 API）
    const originalResponse = await request.get(`/api/skills/${TEST_SKILL.name}`)
    const originalData = await originalResponse.json()
    const originalContent = originalData.content
    
    // 2. 导航到技能库并修改
    await page.goto('/skills')
    await page.waitForURL('**/skills', { timeout: 10000 })
    
    const skillCard = page.locator('.skill-card', { hasText: TEST_SKILL.name })
    await skillCard.locator('[data-testid="edit-skill-btn"]').click()
    
    await page.waitForSelector('.skill-editor textarea', { state: 'visible' })
    await page.locator('.skill-editor textarea').fill(TEST_SKILL.modifiedContent)
    
    // 3. 保存并确认
    await page.click('[data-testid="save-skill-btn"]')
    await waitForDiffModal(page)
    await page.click('.diff-actions button:has-text("确认")')
    await page.waitForSelector('.skill-diff-modal', { state: 'hidden', timeout: 5000 })
    
    // 4. 等待异步备份完成
    await page.waitForTimeout(1000)
    
    // 5. 验证备份文件存在（通过 API 或直接检查文件系统）
    const backupResponse = await request.get('/api/skills/backups')
    const backups = await backupResponse.json()
    
    // 查找包含 cost_allocation 的备份
    const skillBackups = backups.filter((b: any) => b.name.includes(TEST_SKILL.name))
    expect(skillBackups.length).toBeGreaterThan(0)
    
    // 最新的备份内容应与原始内容一致
    const latestBackup = skillBackups[0]
    expect(latestBackup.content).toBe(originalContent)
    
    console.log('✅ 场景5测试通过: 测试备份文件生成')
  })
})

test.describe('WebSocket 连接测试', () => {
  test('WebSocket 连接和重连', async ({ page }) => {
    // 访问首页
    await page.goto('/')
    
    // 等待 WebSocket 连接建立
    await page.waitForFunction(() => {
      return (window as any).__SKILL_DIFF_WS_CONNECTED === true
    }, { timeout: 10000, polling: 500 })
    
    console.log('✅ WebSocket 连接成功')
    
    // 模拟断网后重连
    await page.evaluate(() => {
      // 关闭 WebSocket
      if ((window as any).__SKILL_DIFF_WS__) {
        (window as any).__SKILL_DIFF_WS__.close()
      }
    })
    
    // 等待重连
    await page.waitForFunction(() => {
      return (window as any).__SKILL_DIFF_WS_CONNECTED === true
    }, { timeout: 10000, polling: 500 })
    
    console.log('✅ WebSocket 重连成功')
  })
})
