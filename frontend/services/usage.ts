import { endpoints } from '@/config/api';
import { demoRecentRequests } from '@/mocks/account';
import { getDemoUsage } from '@/mocks/usage';
import type { RecentRequest, ServiceResult, UsageData } from '@/types';
import { read, request } from './api';

export type UsagePeriod = 7 | 30 | 90;

export function getUsage(days: UsagePeriod): Promise<ServiceResult<UsageData>> {
  return read(
    () => request<UsageData>(`${endpoints.usage}?days=${days}`),
    () => getDemoUsage(days),
  );
}

export function listRecentRequests(): Promise<ServiceResult<RecentRequest[]>> {
  return read(
    () => request<RecentRequest[]>(`${endpoints.usage}/requests?limit=8`), // proposé
    () => demoRecentRequests,
  );
}
