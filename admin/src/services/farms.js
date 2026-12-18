import { apiClient } from './client.js'

/**
 * Admin chỉ được ĐỌC farm: BE mở `GET /farms` + `GET /farms/{id}` cho manager + admin.
 * Thêm/sửa/xóa farm vẫn manager-only nên admin app không gọi endpoint ghi.
 * - GET /farms                 : tất cả farm (admin), lọc ?owner_id=; trả kèm X-Total-Count
 * - GET /farms/{id}/members    : thành viên farm (admin đọc được, read-only)
 */
export const adminFarmsApi = {
  list: async (params) => {
    const response = await apiClient.get('/farms', { params })
    const items = Array.isArray(response.data) ? response.data : []
    const totalHeader = Number(response.headers?.['x-total-count'])
    return {
      items,
      total: Number.isFinite(totalHeader) && totalHeader >= 0 ? totalHeader : items.length,
    }
  },
  members: async (farmId) => (await apiClient.get(`/farms/${farmId}/members`, { params: { limit: 100 } })).data,
}
