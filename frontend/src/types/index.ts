export type ServerStatus = 'online' | 'offline' | 'warning' | 'critical' | 'unknown';

export type AuthType = 'ssh_key' | 'password';

export type AlertSeverity = 'info' | 'warning' | 'critical';

export type AlertStatus = 'active' | 'acknowledged' | 'resolved';

export interface User {
  id: number;
  email: string;
  username: string;
  full_name?: string;
  role_id: number;
  is_active: boolean;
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

export interface Alert {
  id: number;
  server_id: number;
  metric_name: string;
  current_value: number;
  threshold_value: number;
  severity: AlertSeverity;
  status: AlertStatus;
  message: string;
  created_at: string;
}
