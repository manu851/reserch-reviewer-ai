import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 90000,
})

api.interceptors.request.use((config) => {
  const token = window.localStorage.getItem('researchmate.accessToken')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

export function apiMessage(error) {
  return error?.response?.data?.detail || error?.message || 'Something went wrong. Please try again.'
}

export default api
