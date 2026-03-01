<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="modelValue" class="skill-diff-modal" @click="handleOverlayClick">
        <div class="modal-container" @click.stop>
          <!-- 头部 -->
          <div class="modal-header">
            <div class="header-title">
              <Icon name="git-compare" />
              <h3>{{ t('skills.diff.title') }}</h3>
            </div>
            <button class="close-btn" @click="handleClose">
              <Icon name="x" />
            </button>
          </div>
          
          <!-- 信息栏 -->
          <div class="modal-info" v-if="diffData">
            <div class="info-item">
              <span class="info-label">{{ t('skills.name') }}:</span>
              <span class="info-value">{{ diffData.skillName }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">{{ t('common.author') }}:</span>
              <span class="info-value">{{ diffData.author }}</span>
            </div>
            <div class="info-item">
              <span class="info-label">{{ t('common.time') }}:</span>
              <span class="info-value">{{ formatTime(diffData.timestamp) }}</span>
            </div>
          </div>
          
          <!-- 内容区域 -->
          <div class="modal-content">
            <DiffViewer 
              v-if="!isEditing && diffData"
              :old-content="diffData.oldContent"
              :new-content="diffData.newContent"
            />
            <DiffEditor
              v-else-if="isEditing"
              :model-value="editedContent"
              :original-content="diffData?.newContent || ''"
              @update:model-value="$emit('update:editedContent', $event)"
            />
            <div v-else class="loading-state">
              <Spinner />
              <p>{{ t('common.loading') }}</p>
            </div>
          </div>
          
          <!-- 操作栏 -->
          <div class="modal-footer">
            <DiffActions
              :is-editing="isEditing"
              @confirm="$emit('confirm')"
              @reject="$emit('reject')"
              @edit="$emit('edit')"
              @cancel-edit="$emit('cancel-edit')"
            />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { useI18n } from '@/composables/useI18n'
import Icon from '@/components/ui/Icon.vue'
import Spinner from '@/components/ui/Spinner.vue'
import DiffViewer from './DiffViewer.vue'
import DiffEditor from './DiffEditor.vue'
import DiffActions from './DiffActions.vue'
import type { SkillDiffData } from '../composables/useSkillDiff'

interface Props {
  modelValue: boolean
  diffData: SkillDiffData | null
  isEditing: boolean
  editedContent: string
}

const props = defineProps<Props>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'update:editedContent', value: string): void
  (e: 'confirm'): void
  (e: 'reject'): void
  (e: 'edit'): void
  (e: 'cancel-edit'): void
  (e: 'close'): void
}>()

const { t } = useI18n()

// 格式化时间
const formatTime = (timestamp: number): string => {
  return new Date(timestamp * 1000).toLocaleString()
}

// 处理关闭
const handleClose = () => {
  emit('update:modelValue', false)
  emit('close')
}

// 处理遮罩点击
const handleOverlayClick = () => {
  // 点击遮罩不关闭，必须通过按钮操作
  // 防止误关闭导致请求超时
}
</script>

<style scoped lang="scss">
.skill-diff-modal {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
}

.modal-container {
  display: flex;
  flex-direction: column;
  width: 90vw;
  max-width: 1200px;
  height: 85vh;
  max-height: 800px;
  background: var(--bg-primary, white);
  border-radius: var(--radius-lg, 12px);
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
  overflow: hidden;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--spacing-md, 16px) var(--spacing-lg, 20px);
  border-bottom: 1px solid var(--border-color, #e5e5e5);
  background: var(--bg-secondary, #f5f5f5);
}

.header-title {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm, 8px);
  
  h3 {
    margin: 0;
    font-size: 18px;
    font-weight: 600;
    color: var(--text-primary, #333);
  }
  
  .icon {
    color: var(--primary-color, #3b82f6);
  }
}

.close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: var(--radius-sm, 6px);
  background: transparent;
  color: var(--text-secondary, #666);
  cursor: pointer;
  transition: all 0.2s;
  
  &:hover {
    background: var(--bg-danger-subtle, rgba(239, 68, 68, 0.1));
    color: var(--danger-color, #ef4444);
  }
}

.modal-info {
  display: flex;
  gap: var(--spacing-lg, 20px);
  padding: var(--spacing-sm, 8px) var(--spacing-lg, 20px);
  background: var(--bg-tertiary, #fafafa);
  border-bottom: 1px solid var(--border-color, #e5e5e5);
  font-size: 13px;
}

.info-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-xs, 4px);
}

.info-label {
  color: var(--text-tertiary, #999);
}

.info-value {
  color: var(--text-primary, #333);
  font-weight: 500;
}

.modal-content {
  flex: 1;
  overflow: hidden;
  padding: var(--spacing-md, 16px);
}

.modal-footer {
  padding: var(--spacing-md, 16px) var(--spacing-lg, 20px);
  border-top: 1px solid var(--border-color, #e5e5e5);
  background: var(--bg-secondary, #f5f5f5);
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  gap: var(--spacing-md, 16px);
  color: var(--text-secondary, #666);
}

// 动画
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.3s ease;
  
  .modal-container {
    transition: transform 0.3s ease, opacity 0.3s ease;
  }
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
  
  .modal-container {
    opacity: 0;
    transform: scale(0.95) translateY(10px);
  }
}

// 响应式
@media (max-width: 768px) {
  .modal-container {
    width: 100vw;
    height: 100vh;
    max-width: none;
    max-height: none;
    border-radius: 0;
  }
  
  .modal-info {
    flex-direction: column;
    gap: var(--spacing-xs, 4px);
  }
}
</style>
