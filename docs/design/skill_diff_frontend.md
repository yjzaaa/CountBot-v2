# Skill Diff 前端设计方案

## 1. 概述

### 1.1 功能描述
`SkillDiff` 页面用于显示 Skill Markdown 文件的修改对比，支持用户确认、拒绝或编辑修改内容。

### 1.2 设计原则
- **最小侵入**: 复用现有组件和样式系统
- **一致性**: 遵循现有 UI 设计规范
- **模块化**: 独立模块，不影响其他功能

## 2. 页面结构

```
frontend/src/modules/skills/
├── SkillDiffModal.vue          # 主弹窗组件
├── components/
│   ├── DiffViewer.vue          # 差异对比组件
│   ├── DiffEditor.vue          # 编辑器组件（编辑模式）
│   └── DiffActions.vue         # 操作按钮组
└── composables/
    └── useSkillDiff.ts         # 组合式函数
```

## 3. 组件设计

### 3.1 SkillDiffModal.vue
主弹窗容器，接收 WebSocket 消息并控制显示。

```vue
<template>
  <Modal 
    v-model="isVisible" 
    :title="t('skills.diff.title')"
    size="xl"
    :close-on-overlay="false"
  >
    <div class="skill-diff-container">
      <!-- Header Info -->
      <DiffHeader 
        :skill-name="diffData.skillName"
        :timestamp="diffData.timestamp"
        :author="diffData.author"
      />
      
      <!-- Diff Content -->
      <div class="diff-content-wrapper">
        <DiffViewer 
          v-if="!isEditing"
          :old-content="diffData.oldContent"
          :new-content="diffData.newContent"
        />
        <DiffEditor
          v-else
          v-model="editedContent"
          :original-content="diffData.newContent"
        />
      </div>
      
      <!-- Action Buttons -->
      <DiffActions
        :is-editing="isEditing"
        @confirm="handleConfirm"
        @reject="handleReject"
        @edit="startEdit"
        @cancel-edit="cancelEdit"
      />
    </div>
  </Modal>
</template>
```

**Props:**
| 属性 | 类型 | 说明 |
|------|------|------|
| diffData | SkillDiffData | 差异数据对象 |
| isVisible | boolean | 控制显示/隐藏 |

**Events:**
| 事件 | 参数 | 说明 |
|------|------|------|
| confirm | { content: string, approved: boolean } | 确认修改 |
| reject | { skillName: string } | 拒绝修改 |

### 3.2 DiffViewer.vue
只读模式下的差异对比展示。

```vue
<template>
  <div class="diff-viewer">
    <div class="diff-side-by-side">
      <div class="diff-panel diff-panel--old">
        <div class="diff-panel__header">
          <span class="diff-label">{{ t('skills.diff.before') }}</span>
        </div>
        <pre class="diff-content"><code v-html="highlightedOldContent"></code></pre>
      </div>
      
      <div class="diff-divider">
        <Icon name="arrow-right" />
      </div>
      
      <div class="diff-panel diff-panel--new">
        <div class="diff-panel__header">
          <span class="diff-label">{{ t('skills.diff.after') }}</span>
          <span v-if="hasChanges" class="diff-badge">{{ changeCount }} changes</span>
        </div>
        <pre class="diff-content"><code v-html="highlightedNewContent"></code></pre>
      </div>
    </div>
  </div>
</template>
```

**Features:**
- 双栏对比视图（左侧：原内容，右侧：新内容）
- 语法高亮（Markdown）
- 变更行高亮显示（增/删/改）
- 行号显示

### 3.3 DiffEditor.vue
编辑模式下的 Markdown 编辑器。

```vue
<template>
  <div class="diff-editor">
    <div class="editor-toolbar">
      <Button 
        v-for="tool in markdownTools" 
        :key="tool.name"
        size="sm"
        variant="ghost"
        @click="insertMarkdown(tool.prefix, tool.suffix)"
      >
        <Icon :name="tool.icon" />
      </Button>
    </div>
    
    <textarea
      v-model="localContent"
      class="editor-textarea"
      :placeholder="t('skills.diff.editPlaceholder')"
      @input="handleInput"
    />
    
    <div class="editor-preview" v-if="showPreview">
      <div class="preview-header">{{ t('skills.diff.preview') }}</div>
      <div class="preview-content" v-html="renderedMarkdown"></div>
    </div>
  </div>
</template>
```

**Features:**
- Markdown 实时预览
- 工具栏快捷操作
- 自动保存草稿到 localStorage
- 字符计数

### 3.4 DiffActions.vue
操作按钮组。

```vue
<template>
  <div class="diff-actions">
    <template v-if="!isEditing">
      <Button variant="danger" @click="$emit('reject')">
        <Icon name="x" />
        {{ t('common.reject') }}
      </Button>
      <Button variant="secondary" @click="$emit('edit')">
        <Icon name="edit" />
        {{ t('common.edit') }}
      </Button>
      <Button variant="primary" @click="$emit('confirm')">
        <Icon name="check" />
        {{ t('common.confirm') }}
      </Button>
    </template>
    
    <template v-else>
      <Button variant="secondary" @click="$emit('cancel-edit')">
        {{ t('common.cancel') }}
      </Button>
      <Button variant="primary" @click="$emit('confirm')">
        {{ t('common.saveAndConfirm') }}
      </Button>
    </template>
  </div>
</template>
```

## 4. 组合式函数

### 4.1 useSkillDiff.ts

```typescript
import { ref, computed } from 'vue'
import { useI18n } from '@/composables/useI18n'
import { useToast } from '@/composables/useToast'
import { useWebSocket } from '@/composables/useWebSocket'

export interface SkillDiffData {
  skillName: string
  skillPath: string
  oldContent: string
  newContent: string
  timestamp: number
  author: string
  requestId: string
}

export interface SkillDiffResponse {
  requestId: string
  approved: boolean
  content?: string
  rejected?: boolean
}

export function useSkillDiff() {
  const { t } = useI18n()
  const { showToast } = useToast()
  const ws = useWebSocket()
  
  const isVisible = ref(false)
  const isEditing = ref(false)
  const diffData = ref<SkillDiffData | null>(null)
  const editedContent = ref('')
  
  // 监听 WebSocket 消息
  ws.onMessage('skill:diff_request', (data: SkillDiffData) => {
    diffData.value = data
    editedContent.value = data.newContent
    isVisible.value = true
    isEditing.value = false
    
    showToast({
      type: 'info',
      message: t('skills.diff.newRequest', { name: data.skillName }),
      duration: 0 // 不自动关闭
    })
  })
  
  const startEdit = () => {
    isEditing.value = true
    editedContent.value = diffData.value?.newContent || ''
  }
  
  const cancelEdit = () => {
    isEditing.value = false
    editedContent.value = diffData.value?.newContent || ''
  }
  
  const handleConfirm = async () => {
    if (!diffData.value) return
    
    const response: SkillDiffResponse = {
      requestId: diffData.value.requestId,
      approved: true,
      content: isEditing.value ? editedContent.value : diffData.value.newContent
    }
    
    ws.send('skill:diff_response', response)
    isVisible.value = false
    
    showToast({
      type: 'success',
      message: t('skills.diff.approved')
    })
  }
  
  const handleReject = () => {
    if (!diffData.value) return
    
    const response: SkillDiffResponse = {
      requestId: diffData.value.requestId,
      approved: false,
      rejected: true
    }
    
    ws.send('skill:diff_response', response)
    isVisible.value = false
    
    showToast({
      type: 'warning',
      message: t('skills.diff.rejected')
    })
  }
  
  return {
    isVisible,
    isEditing,
    diffData,
    editedContent,
    startEdit,
    cancelEdit,
    handleConfirm,
    handleReject
  }
}
```

## 5. 样式设计

复用现有 CSS 变量和组件样式：

```scss
// styles/components/skill-diff.scss
.skill-diff-container {
  display: flex;
  flex-direction: column;
  height: 80vh;
  max-height: 800px;
}

.diff-content-wrapper {
  flex: 1;
  overflow: hidden;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  margin: var(--spacing-md) 0;
}

.diff-side-by-side {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  height: 100%;
}

.diff-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  
  &__header {
    padding: var(--spacing-sm) var(--spacing-md);
    background: var(--bg-secondary);
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  
  &--old {
    background: var(--bg-danger-subtle);
  }
  
  &--new {
    background: var(--bg-success-subtle);
  }
}

.diff-content {
  flex: 1;
  overflow: auto;
  padding: var(--spacing-md);
  margin: 0;
  font-family: var(--font-mono);
  font-size: 13px;
  line-height: 1.6;
}

.diff-line {
  &--added {
    background: var(--diff-add-bg);
    color: var(--diff-add-text);
  }
  
  &--removed {
    background: var(--diff-remove-bg);
    color: var(--diff-remove-text);
  }
  
  &--modified {
    background: var(--diff-modify-bg);
  }
}

.diff-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--spacing-md);
  padding-top: var(--spacing-md);
  border-top: 1px solid var(--border-color);
}
```

## 6. 路由和入口

### 6.1 在 App.vue 中添加全局弹窗

```vue
<template>
  <div id="app">
    <RouterView />
    
    <!-- Global Skill Diff Modal -->
    <SkillDiffModal
      v-model="skillDiff.isVisible"
      :diff-data="skillDiff.diffData"
      :is-editing="skillDiff.isEditing"
      v-model:edited-content="skillDiff.editedContent"
      @confirm="skillDiff.handleConfirm"
      @reject="skillDiff.handleReject"
      @edit="skillDiff.startEdit"
      @cancel-edit="skillDiff.cancelEdit"
    />
  </div>
</template>

<script setup lang="ts">
import { useSkillDiff } from '@/modules/skills/composables/useSkillDiff'

const skillDiff = useSkillDiff()
</script>
```

## 7. 国际化

在 `i18n/locales/zh-CN.json` 和 `en-US.json` 中添加：

```json
{
  "skills": {
    "diff": {
      "title": "技能文件变更确认",
      "before": "修改前",
      "after": "修改后",
      "newRequest": "技能 '{name}' 有待确认的变更",
      "approved": "变更已确认并应用",
      "rejected": "变更已拒绝",
      "editPlaceholder": "在此编辑技能内容...",
      "preview": "预览",
      "changes": "{count} 处变更"
    }
  }
}
```

## 8. 与后端交互

WebSocket 消息格式详见 `websocket_protocol.md`。

---

**作者**: Kimi
**日期**: 2026-03-01
**版本**: 1.0
