<template>
  <div class="diff-viewer">
    <div class="diff-side-by-side">
      <!-- 左侧：修改前 -->
      <div class="diff-panel diff-panel--old">
        <div class="diff-panel__header">
          <span class="diff-label">{{ t('skills.diff.before') }}</span>
          <span v-if="oldContentLength" class="diff-meta">
            {{ formatBytes(oldContentLength) }}
          </span>
        </div>
        <div class="diff-content">
          <pre><code v-html="highlightedOldContent"></code></pre>
        </div>
      </div>
      
      <!-- 中间分隔 -->
      <div class="diff-divider">
        <Icon name="arrow-right" />
      </div>
      
      <!-- 右侧：修改后 -->
      <div class="diff-panel diff-panel--new">
        <div class="diff-panel__header">
          <span class="diff-label">{{ t('skills.diff.after') }}</span>
          <span v-if="hasChanges" class="diff-badge">
            {{ changeCount }} {{ t('skills.diff.changes', changeCount) }}
          </span>
          <span v-if="newContentLength" class="diff-meta">
            {{ formatBytes(newContentLength) }}
          </span>
        </div>
        <div class="diff-content">
          <pre><code v-html="highlightedNewContent"></code></pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from '@/composables/useI18n'
import Icon from '@/components/ui/Icon.vue'

interface Props {
  oldContent: string
  newContent: string
}

const props = defineProps<Props>()
const { t } = useI18n()

// 计算属性
const oldContentLength = computed(() => props.oldContent?.length || 0)
const newContentLength = computed(() => props.newContent?.length || 0)

const hasChanges = computed(() => props.oldContent !== props.newContent)

const changeCount = computed(() => {
  // 简单估算：基于行数差异
  const oldLines = props.oldContent.split('\n').length
  const newLines = props.newContent.split('\n').length
  return Math.abs(newLines - oldLines) + 1
})

// 简单的高亮（转义 HTML）
const escapeHtml = (text: string): string => {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}

const highlightedOldContent = computed(() => {
  return escapeHtml(props.oldContent || '')
})

const highlightedNewContent = computed(() => {
  return escapeHtml(props.newContent || '')
})

// 格式化字节数
const formatBytes = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
}
</script>

<style scoped lang="scss">
.diff-viewer {
  height: 100%;
  overflow: hidden;
}

.diff-side-by-side {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  height: 100%;
  gap: 0;
}

.diff-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: var(--radius-md);
  
  &--old {
    background: var(--bg-danger-subtle, rgba(239, 68, 68, 0.05));
    border: 1px solid var(--border-color);
  }
  
  &--new {
    background: var(--bg-success-subtle, rgba(34, 197, 94, 0.05));
    border: 1px solid var(--border-color);
  }
  
  &__header {
    padding: var(--spacing-sm, 8px) var(--spacing-md, 16px);
    background: var(--bg-secondary, #f5f5f5);
    border-bottom: 1px solid var(--border-color, #e5e5e5);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 14px;
    font-weight: 500;
  }
}

.diff-label {
  color: var(--text-primary);
}

.diff-meta {
  font-size: 12px;
  color: var(--text-tertiary);
  font-weight: normal;
}

.diff-badge {
  background: var(--primary-color);
  color: white;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.diff-divider {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 var(--spacing-sm, 8px);
  color: var(--text-tertiary);
}

.diff-content {
  flex: 1;
  overflow: auto;
  padding: var(--spacing-md, 16px);
  
  pre {
    margin: 0;
    font-family: var(--font-mono, 'Fira Code', monospace);
    font-size: 13px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-word;
  }
  
  code {
    display: block;
  }
}
</style>
