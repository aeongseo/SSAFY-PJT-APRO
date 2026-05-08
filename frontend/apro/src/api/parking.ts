import { useMutation } from '@tanstack/react-query';
import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
});

// 입차 요청 API
export const useEntryMutation = () => {
  return useMutation({
    mutationFn: async (licensePlate: string) => {
      const { data } = await api.post('/api/parking/entry', {
        license_plate: licensePlate,
      });
      return data;
    },
  });
};