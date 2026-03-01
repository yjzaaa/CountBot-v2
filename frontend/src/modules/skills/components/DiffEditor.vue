<template>
  <div class="diff-editor">
    <!-- 工具栏 -->
    <div class="editor-toolbar">
      <div class="toolbar-left">
        <Button 
          v-for="tool in markdownTools" 
          :key="tool.name"
          size="sm"
          variant="ghost"
          @click="insertMarkdown(tool.prefix, tool.suffix)"
          :title="tool.title"
        >
          <Icon :name="tool.icon" />
        </Button>
      </div>
      <div class="toolbar-right">
        <Button
          size="sm"
          variant="ghost"
          @click="showPreview = !showPreview"
          :class="{ active: showPreview }"
        >
          <Icon :name="showPreview ? 'eye-off' : 'eye'" />
          {{ showPreview ? t('common.hide') : t('common.preview') }}
        </Button>
      </div>
    </div>
    
    <!-- 编辑器区域 -->
    <div class="editor-main" :class="{ 'has-preview': showPreview }">
      <textarea
        ref="textareaRef"
        v-model="localContent"
        class="editor-textarea"
        :placeholder="t('skills.diff.editPlaceholder')"
        @input="handleInput"
        @keydown="handleKeydown"
      />
      
      <!-- 预览区域 -->
      <div v-if="showPreview" class="editor-preview">
        <div class="preview-header">{{ t('skills.diff.preview') }}</div>
        <div class="preview-content" v-html="renderedMarkdown"></div>
      </div>
    </div>
    
    <!-- 底部状态栏 -->
    <div class="editor-statusbar">
      <span>{{ charCount }} {{ t('common.chars') }}</span>
      <span>{{ lineCount }} {{ t('common.lines') }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useI18n } from '@/composables/useI18n'
import Button from '@/components/ui/Button.vue'
import Icon from '@/components/ui/Icon.vue'

interface Props {
  modelValue: string
  originalContent?: string
}

const props = withDefaults(defineProps<Props>(), {
  originalContent: ''
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const { t } = useI18n()

// 响应式数据
const localContent = ref(props.modelValue)
const showPreview = ref(false)
const textareaRef = ref<HTMLTextAreaElement>()

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  if (newVal !== localContent.value) {
    localContent.value = newVal
  }
})

// 监听本地值变化
watch(localContent, (newVal) => {
  emit('update:modelValue', newVal)
})

// 计算属性
const charCount = computed(() => localContent.value.length)
const lineCount = computed(() => localContent.value.split('\n').length)

const renderedMarkdown = computed(() => {
  // 简单的 Markdown 渲染（实际项目中可以使用 marked 等库）
  let html = localContent.value
    // 转义 HTML
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    // 标题
    .replace(/^### (.*$)/gim, '<h3>$1</h3>')
    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
    .replace(/^# (.*$)/gim, '<h1>$1</h1>')
    // 粗体和斜体
    .replace(/\*\*\*(.*?)\*\*\*/g, '<strong><em>$1</em></strong>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    // 代码块
    .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    // 列表
    .replace(/^\* (.*$)/gim, '<ul><li>$1</li></ul>')
    .replace(/^- (.*$)/gim, '<ul><li>$1</li></ul>')
    .replace(/^\d+\. (.*$)/gim, '<ol><li>$1</li></ol>')
    // 链接
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
    // 换行
    .replace(/\n/g, '<br>')
  
  return html
})

// Markdown 工具
const markdownTools = [
  { name: 'bold', icon: 'bold', title: 'Bold', prefix: '**', suffix: '**' },
  { name: 'italic', icon: 'italic', title: 'Italic', prefix: '*', suffix: '*' },
  { name: 'heading', icon: 'heading', title: 'Heading', prefix: '## ', suffix: '' },
  { name: 'code', icon: 'code', title: 'Code', prefix: '`', suffix: '`' },
  { name: 'link', icon: 'link', title: 'Link', prefix: '[', suffix: '](url)' },
  { name: 'list', icon: 'list', title: 'List', prefix: '- ', suffix: '' },
  { name: 'quote', icon: 'quote', title: 'Quote', prefix: '> ', suffix: '' },
]

// 方法
const insertMarkdown = (prefix: string, suffix: string) => {
  const textarea = textareaRef.value
  if (!textarea) return
  
  const start = textarea.selectionStart
  const end = textarea.selectionEnd
  const text = localContent.value
  const before = text.substring(0, start)
  const selection = text.substring(start, end)
  const after = text.substring(end)
  
  localContent.value = before + prefix + (selection || 'text') + suffix + after
  
  // 恢复焦点和选区
  nextTick(() => {
    textarea.focus()
    const newCursorPos = start + prefix.length + (selection ? selection.length : 4)
    textarea.setSelectionRange(newCursorPos, newCursorPos)
  })
}

const handleInput = () => {
  // 自动保存草稿到 localStorage
  localStorage.setItem('skill_diff_draft', localContent.value)
}

const handleKeydown = (e: KeyboardEvent) => {
  // Tab 键插入空格
  if (e.key === 'Tab') {
    e.preventDefault()
    insertMarkdown('  ', '')
  }
  
  // Ctrl+S 保存
  if (e.ctrlKey && e.key === 's') {
    e.preventDefault()
    handleInput()
  }
}
</script>

<style scoped lang="scss">
.diff-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  border: 1px solid var(--border-color, #e5e5e5);
  border-radius: var(--radius-md, 8px);
  overflow: hidden;
}

.editor-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--spacing-sm, 8px) var(--spacing-md, 16px);
  background: var(--bg-secondary, #f5f5f5);
  border-bottom: 1px solid var(--border-color, #e5e5e5);
  gap: var(--spacing-sm, 8px);
}

.toolbar-left {
  display: flex;
  gap: 4px;
}

.toolbar-right {
  .active {
    background: var(--bg-primary, #3b82f6);
    color: white;
  }
}

.editor-main {
  flex: 1;
  display: flex;
  overflow: hidden;
  
  &.has-preview {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
}

.editor-textarea {
  flex: 1;
  width: 100%;
  padding: var(--spacing-md, 16px);
  border: none;
  outline: none;
  resize: none;
  font-family: var(--font-mono, 'Fira Code', monospace);
  font-size: 14px;
  line-height: 1.6;
  background: var(--bg-primary, white);
  color: var(--text-primary, #333);
}

.editor-preview {
  border-left: 1px solid var(--border-color, #e5e5e5);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  
  .preview-header {
    padding: var(--spacing-sm, 8px) var(--spacing-md, 16px);
    background: var(--bg-secondary, #f5f5f5);
    border-bottom: 1px solid var(--border-color, #e5e5e5);
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
  }
  
  .preview-content {
    flex: 1;
    padding: var(--spacing-md, 16px);
    overflow: auto;
    font-size: 14px;
    line-height: 1.6;
    
    :deep(h1) { font-size: 1.5em; margin: 0.5em 0; }
    :deep(h2) { font-size: 1.3em; margin: 0.5em 0; }
    :deep(h3) { font-size: 1.1em; margin: 0.5em 0; }
    :deep(code) {
      background: var(--bg-secondary, #f5f5f5);
      padding: 2px 4px;
      border-radius: 4px;
      font-family: monospace;
    }
    :deep(pre) {
      background: var(--bg-secondary, #f5f5f5);
      padding: var(--spacing-md, 16px);
      border-radius: 8px;
      overflow: auto;
    }
    :deep(a) {
      color: var(--primary-color, #3b82f6);
      text-decoration: none;
      &:hover { text-decoration: underline; }
    }
  }
}

.editor-statusbar {
  display: flex;
  gap: var(--spacing-lg, 16px);
  padding: var(--spacing-xs, 4px) var(--spacing-md, 16px);
  background: var(--bg-secondary, #f5f5f5);
  border-top: 1px solid var(--border-color, #e5e5e5);
  font-size: 12px;
  color: var(--text-tertiary, #999);
}
</style>
