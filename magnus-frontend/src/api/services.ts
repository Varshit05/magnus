import { apiClient } from './client';
import type { StudentDTO, DocumentDTO, VerificationResultDTO, MlAnalysisResponseDTO } from '@/types';

export const studentService = {
  register: async (name: string): Promise<StudentDTO> => {
    const response = await apiClient.post<StudentDTO>('/students/register', { name });
    return response.data;
  },
  listAll: async (): Promise<StudentDTO[]> => {
    const response = await apiClient.get<StudentDTO[]>('/students');
    return response.data;
  },
};

export const documentService = {
  upload: async (file: File, studentId: string): Promise<DocumentDTO> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('studentId', studentId);
    
    const response = await apiClient.post<DocumentDTO>('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
  listByStudent: async (studentId: string): Promise<DocumentDTO[]> => {
    const response = await apiClient.get<DocumentDTO[]>(`/documents/student/${studentId}`);
    return response.data;
  },
  download: async (documentId: string, fileName: string): Promise<void> => {
    const response = await apiClient.get(`/documents/${documentId}/download`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', fileName || 'document');
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

export const verificationService = {
  verifyByFile: async (file: File): Promise<VerificationResultDTO> => {
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      const response = await apiClient.post<VerificationResultDTO>('/verify', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      return response.data;
    } catch (error: any) {
      if (error.response?.status === 404) {
        return error.response.data as VerificationResultDTO;
      }
      throw error;
    }
  },
  getById: async (id: string): Promise<DocumentDTO> => {
    const response = await apiClient.get<DocumentDTO>(`/verify/${id}`);
    return response.data;
  },
  analyzeForgery: async (file: File, documentId?: string): Promise<MlAnalysisResponseDTO> => {
    const formData = new FormData();
    formData.append('file', file);
    if (documentId && documentId.trim()) {
      formData.append('documentId', documentId.trim());
    }

    const response = await apiClient.post<MlAnalysisResponseDTO>('/verify/analyze', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
  checkHealth: async (): Promise<string> => {
    const response = await apiClient.get('/health', { responseType: 'text' });
    return response.data;
  },
};
