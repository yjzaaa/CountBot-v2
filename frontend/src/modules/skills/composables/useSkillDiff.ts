/** Skill Diff 组合式函数 */

import { ref, computed } from 'vue'
import { useI18n } from '@/composables/useI18n'
import { useToast } from '@/composables/useToast'

// WebSocket 消息类型
export interface SkillDiffData {
  requestId: string
  skillName: string
  skillPath: string
  oldContent: string
  newContent: string
  timestamp: number
  author: string
}

export interface SkillDiffResponse {
  requestId: string
  approved: boolean
  content?: string
  rejected?: boolean
}

// WebSocket 发送函数类型
type SendFn = (event: string, data: unknown) => void

export function useSkillDiff(sendFn?: SendFn) {
  const { t } = useI18n()
  const { showToast } = useToast()
  
  const isVisible = ref(false)
  const isEditing = ref(false)
  const diffData = ref<SkillDiffData | null>(null)
  const editedContent = ref('')
  
  // 计算属性
  const hasData = computed(() => diffData.value !== null)
  
  // 处理 WebSocket 消息
  const handleDiffRequest = (data: SkillDiffData) => {
    // 验证数据完整性（包括空字符串检查）
    if (!data || !data.requestId || !data.skillName || data.skillName.trim() === '') {
      console.error('[useSkillDiff] Invalid diff request data:', data)
      return
    }
    
    console.log('[useSkillDiff] Received diff request:', {
      requestId: data.requestId,
      skillName: data.skillName,
      author: data.author,
      hasOldContent: !!data.oldContent,
      hasNewContent: !!data.newContent
    })
    
    diffData.value = data
    editedContent.value = data.newContent
    isVisible.value = true
    isEditing.value = false
    
    showToast({
      type: 'info',
      message: t('skills.diff.newRequest', { name: data.skillName }),
      duration: 5000
    })
  }
  
  const startEdit = () => {
    isEditing.value = true
    editedContent.value = diffData.value?.newContent || ''
  }
  
  const cancelEdit = () => {
    isEditing.value = false
    editedContent.value = diffData.value?.newContent || ''
  }
  
  const handleConfirm = () => {
    if (!diffData.value) return
    
    const response: SkillDiffResponse = {
      requestId: diffData.value.requestId,
      approved: true,
      content: isEditing.value ? editedContent.value : diffData.value.newContent
    }
    
    // 发送响应到后端
    if (sendFn) {
      sendFn('skill:diff_response', response)
    }
    
    isVisible.value = false
    
    showToast({
      type: 'success',
      message: t('skills.diff.approved')
    })
    
    // 清理
    setTimeout(() => {
      diffData.value = null
      editedContent.value = ''
      isEditing.value = false
    }, 300)
  }
  
  const handleReject = () => {
    if (!diffData.value) return
    
    const response: SkillDiffResponse = {
      requestId: diffData.value.requestId,
      approved: false,
      rejected: true
    }
    
    // 发送响应到后端
    if (sendFn) {
      sendFn('skill:diff_response', response)
    }
    
    isVisible.value = false
    
    showToast({
      type: 'warning',
      message: t('skills.diff.rejected')
    })
    
    // 清理
    setTimeout(() => {
      diffData.value = null
      editedContent.value = ''
      isEditing.value = false
    }, 300)
  }
  
  const closeModal = () => {
    // 取消请求
    if (diffData.value && sendFn) {
      sendFn('skill:diff_cancel', { requestId: diffData.value.requestId })
    }
    
    isVisible.value = false
    
    // 清理
    setTimeout(() => {
      diffData.value = null
      editedContent.value = ''
      isEditing.value = false
    }, 300)
  }
  
  return {
    // 状态
    isVisible,
    isEditing,
    diffData,
    editedContent,
    hasData,
    
    // 方法
    handleDiffRequest,
    startEdit,
    cancelEdit,
    handleConfirm,
    handleReject,
    closeModal
  }
}
