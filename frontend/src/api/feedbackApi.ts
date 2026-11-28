import { api } from '../api';
import type {
  Feedback,
  FeedbackComment,
  FeedbackType,
} from '../types/feedback';

export interface CreateFeedbackData {
  feedback_type: FeedbackType;
  subject: string;
  message: string;
}

export async function getFeedback(): Promise<Feedback[]> {
  const response = await api.get<Feedback[]>('/feedback/');
  return response.data;
}

export async function createFeedback(
  data: CreateFeedbackData,
): Promise<Feedback> {
  const response = await api.post<Feedback>('/feedback/', data);
  return response.data;
}

export async function addFeedbackComment(
  feedbackId: number,
  message: string,
): Promise<FeedbackComment> {
  const response = await api.post<FeedbackComment>(
    `/feedback/${feedbackId}/comments/`,
    { message, is_internal: false },
  );

  return response.data;
}