export type ServerStatus = 'online' | 'offline' | 'warning' | 'critical' | 'unknown';

export type AuthType = 'ssh_key' | 'password';

export type AlertSeverity = 'info' | 'warning' | 'critical';

export type AlertStatus = 'active' | 'acknowledged' | 'resolved';

export type IncidentStatus = 'open' | 'investigating' | 'acknowledged' | 'resolved' | 'closed';

export interface Role {
  id: number;
  name: string;
  description?: string;
  permissions?: string[];
}

export interface User {
  id: number;
  email: string;
  username: string;
  full_name?: string;
  role_id: number;
  role?: Role;
  permissions?: string[];
  is_active: boolean;
  last_login_at?: string;
  created_at?: string;
}

export interface Server {
  id: number;
  name: string;
  hostname: string;
  ssh_port: number;
  ssh_username: string;
  auth_type: AuthType;
  tags?: string;
  monitoring_interval: number;
  is_active?: boolean;
  status: ServerStatus;
  last_check_at?: string;
  last_error?: string;
  created_at: string;
}

export interface ServerMetric {
  id: number;
  server_id: number;
  created_at: string;
  cpu_usage_percent: number;
  cpu_cores?: number;
  load_avg_1m?: number;
  load_avg_5m?: number;
  load_avg_15m?: number;
  memory_total_mb: number;
  memory_used_mb: number;
  memory_free_mb: number;
  memory_usage_percent: number;
  disk_total_gb: number;
  disk_used_gb: number;
  disk_free_gb: number;
  disk_usage_percent: number;
  network_rx_bytes?: number;
  network_tx_bytes?: number;
  uptime_seconds?: number;
  os_name?: string;
  kernel_version?: string;
  running_processes_count?: number;
  top_processes_snapshot?: string;
  monitored_services_status?: string;
}

export interface OverviewStats {
  total_servers: number;
  online_servers: number;
  offline_servers: number;
  warning_servers: number;
  critical_servers: number;
  active_alerts: number;
  open_incidents: number;
}

export interface TimeseriesPoint {
  time: string;
  cpu: number;
  memory: number;
  disk: number;
}

export interface PollResult {
  server_id: number;
  success: boolean;
  status: ServerStatus;
  simulated: boolean;
  message: string;
  metric?: ServerMetric;
  alerts_triggered: number;
}

export interface Alert {
  id: number;
  server_id: number;
  server_name?: string;
  metric_name: string;
  current_value: number;
  threshold_value: number;
  severity: AlertSeverity;
  status: AlertStatus;
  message: string;
  created_at: string;
  resolved_at?: string;
}

export interface AlertThreshold {
  server_id?: number | null;
  cpu_warning_percent: number;
  cpu_critical_percent: number;
  memory_warning_percent: number;
  memory_critical_percent: number;
  disk_warning_percent: number;
  disk_critical_percent: number;
  cooldown_minutes: number;
  is_enabled: boolean;
}

export interface IncidentNote {
  id: number;
  incident_id: number;
  user_id: number;
  author_username?: string;
  note: string;
  created_at: string;
}

export interface Incident {
  id: number;
  server_id: number;
  server_name?: string;
  alert_id?: number;
  title: string;
  description: string;
  status: IncidentStatus;
  assigned_user_id?: number;
  resolved_at?: string;
  resolution_summary?: string;
  created_at: string;
  updated_at?: string;
  notes?: IncidentNote[];
}

export interface AuditLog {
  id: number;
  user_id?: number | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  ip_address?: string | null;
  details?: string | null;
  created_at: string;
}

export interface ServerReportRow {
  server_id: number;
  name: string;
  hostname: string;
  status: ServerStatus;
  checks_count: number;
  avg_cpu_percent: number;
  avg_memory_percent: number;
  avg_disk_percent: number;
  active_alerts: number;
  uptime_percentage: number;
}

export interface ReportSummary {
  report_period: string;
  hours: number;
  average_uptime_percentage: number;
  total_servers: number;
  total_outages: number;
  total_alerts: number;
  critical_alerts: number;
  warning_alerts: number;
  resolved_alerts: number;
  open_incidents: number;
  resolved_incidents: number;
  mean_time_to_recovery_minutes: number;
  total_metrics_collected: number;
  window_metrics_collected: number;
  servers: ServerReportRow[];
}

export interface NotificationSettings {
  telegram_enabled: boolean;
  telegram_chat_configured: boolean;
  discord_enabled: boolean;
  channels: string[];
}

export type AssistantMode = 'llm' | 'builtin';

export interface AssistantToolTrace {
  tool: string;
  status: 'ok' | 'blocked' | 'error';
  summary: string;
}

export interface AssistantChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  in_scope?: boolean;
  mode?: AssistantMode;
  model?: string | null;
  tools_used?: AssistantToolTrace[];
  suggestions?: string[];
  fallback_used?: boolean;
  note?: string | null;
  isError?: boolean;
}

export interface AssistantChatResponse {
  reply: string;
  in_scope: boolean;
  mode: AssistantMode;
  model?: string | null;
  tools_used: AssistantToolTrace[];
  suggestions: string[];
  fallback_used: boolean;
  note?: string | null;
  created_at: string;
}

export interface AssistantStatus {
  available: boolean;
  mode: AssistantMode;
  llm_configured: boolean;
  model?: string | null;
  scope_description: string;
  capabilities: string[];
  suggested_questions: string[];
}
