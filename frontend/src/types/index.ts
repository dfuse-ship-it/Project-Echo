export type UserRole = "ADMINISTRATOR" | "MANAGER" | "EMPLOYEE";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  job_title?: string | null;
  organization_id: string;
  organization_name: string;
  department_id?: string | null;
  department_name?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Department {
  id: string;
  name: string;
  description?: string | null;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  code?: string | null;
  description?: string | null;
  status: "ACTIVE" | "AT_RISK" | "COMPLETED" | "ON_HOLD";
  budget?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  document_count: number;
  decision_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: string;
  title: string;
  original_filename: string;
  file_type: string;
  mime_type: string;
  file_size_bytes: number;
  document_date?: string | null;
  processing_status: "PENDING" | "PROCESSING" | "PROCESSED" | "FAILED";
  error_message?: string | null;
  access_level: "ORG_WIDE" | "DEPARTMENT" | "PROJECT" | "RESTRICTED";
  chunk_count: number;
  summary?: string | null;
  topics: string[];
  department_id?: string | null;
  department_name?: string | null;
  project_id?: string | null;
  project_name?: string | null;
  uploaded_by_id?: string | null;
  uploaded_by_name?: string | null;
  created_at: string;
  updated_at: string;
  extracted_text?: string;
  chunks?: Array<{
    id: string;
    chunk_index: number;
    heading?: string | null;
    content: string;
    token_count: number;
  }>;
}

export interface Citation {
  citation_index: number;
  chunk_id: string;
  document_id: string;
  document_title: string;
  file_type: string;
  document_date?: string | null;
  project_id?: string | null;
  project_name?: string | null;
  heading?: string | null;
  chunk_index: number;
  similarity_score: number;
  relevance_score: number;
  excerpt: string;
}

export interface CrossDocumentLink {
  from_document_id: string;
  from_title: string;
  from_date?: string | null;
  to_document_id: string;
  to_title: string;
  to_date?: string | null;
  relationship: string;
  project_name?: string | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  cross_document_links: CrossDocumentLink[];
  was_voice: boolean;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  project_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TimelineEvent {
  id: string;
  kind: string;
  event_type: string;
  title: string;
  description: string;
  event_date?: string | null;
  project_id?: string | null;
  project_name?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  document_id: string;
  document_title: string;
  owner?: string | null;
  source_excerpt?: string | null;
}

export interface GraphNode {
  id: string;
  entity_id: string;
  node_type: "DOCUMENT" | "PROJECT" | "MEETING" | "DECISION" | "DEPARTMENT";
  label: string;
  subtitle: string;
  metadata: Record<string, any>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship: string;
  label: string;
}

export interface DashboardData {
  metrics: {
    total_documents: number;
    processed_documents: number;
    total_chunks: number;
    active_projects: number;
  };
  recent_uploads: Array<{
    id: string;
    title: string;
    file_type: string;
    processing_status: string;
    document_date?: string | null;
    project_name?: string | null;
    department_name?: string | null;
    created_at: string;
  }>;
  recent_decisions: Array<{
    id: string;
    document_id: string;
    title: string;
    event_type: string;
    event_date?: string | null;
    project_name?: string | null;
  }>;
  recent_searches: Array<{
    id: string;
    title: string;
    updated_at: string;
  }>;
  frequent_topics: Array<{ topic: string; count: number }>;
  department_distribution: Array<{ department: string; count: number }>;
  document_activity_chart: Array<{ period: string; uploads: number; chunks: number }>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    user_name: string;
    status: string;
    created_at: string;
  }>;
}
