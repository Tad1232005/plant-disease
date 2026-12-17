import { apiClient } from './client.js'

// Sẵn sàng dùng khi backend mở CRUD /farms.
export const farmsApi = {
  list: async (params) => (await apiClient.get('/farms', { params })).data,
  myFarms: async (params) => (await apiClient.get('/me/farms', { params })).data,
  create: async (payload) => (await apiClient.post('/farms', payload)).data,
  update: async (id, payload) => (await apiClient.put(`/farms/${id}`, payload)).data,
  remove: async (id) => (await apiClient.delete(`/farms/${id}`)).data,
}
