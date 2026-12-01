import { http } from "@/utils/request";
import type { DashboardSummary, SkuVelocityRow } from "@/types/api";

export const reportApi = {
  dashboard: (params?: Record<string, unknown>) =>
    http.get<DashboardSummary>("/reports/dashboard", params),
  skuVelocity: (params?: Record<string, unknown>) =>
    http.get<SkuVelocityRow[]>("/reports/sku-velocity", params),
  exportSalesPerformance: () =>
    http.download("/reports/sales-performance/export", "sales_performance.xlsx"),
  exportCustomerStatement: (customerId: number, period?: string) =>
    http.download(
      `/reports/customers/${customerId}/statement/export`,
      `statement_${customerId}.xlsx`,
      period ? { period } : undefined,
    ),
};
