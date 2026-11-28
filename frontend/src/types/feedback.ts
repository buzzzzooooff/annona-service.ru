export type FeedbackType = 'complaint' | 'suggestion' | 'question';

export type FeedbackStatus =
  | 'new'
  | 'in_progress'
  | 'waiting'
  | 'resolved'
  | 'closed';

export interface FeedbackComment {
  id: number;
  feedback: number;
  author: number;
  author_name: string;
  message: string;
  is_internal: boolean;
  created_at: string;
}

export interface FeedbackStatusHistory {
  id: number;
  feedback: number;
  old_status: FeedbackStatus | '';
  new_status: FeedbackStatus;
  changed_by: number;
  changed_by_name: string;
  comment: string;
  created_at: string;
}

export interface FeedbackAttachment {
  id: number;
  feedback: number;
  uploaded_by: number;
  file: string;
  uploaded_at: string;
}

export interface Feedback {
  id: number;
  employee: number;
  employee_name: string;
  organization: number;
  office: number;
  feedback_type: FeedbackType;
  subject: string;
  message: string;
  status: FeedbackStatus;
  assigned_operator: number | null;
  assigned_operator_name: string | null;
  comments: FeedbackComment[];
  attachments: FeedbackAttachment[];
  status_history: FeedbackStatusHistory[];
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}