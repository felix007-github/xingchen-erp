import { http } from "@/utils/request";
import type { InventoryBatch, InventoryLog, StockSummaryRow } from "@/types/api";

export const inventoryApi = {
  listBatches: (params?: Record<string, unknown>) =>
    http.get<InventoryBatch[]>("/inventory/batches", params),
  inbound: (data: Record<string, unknown>) => http.post<InventoryBatch>("/inventory/inbound", data),
  fefoDeduct: (data: Record<string, unknown>) => http.post("/inventory/fefo-deduct", data),
  lockBatch: (data: Record<string, unknown>) => http.post<InventoryBatch>("/inventory/lock", data),
  unlockBatch: (data: Record<string, unknown>) =>
    http.post<InventoryBatch>("/inventory/unlock", data),
  stockSummary: (warehouseId?: number) =>
    http.get<StockSummaryRow[]>(
      "/inventory/summary",
      warehouseId !== undefined ? { warehouse_id: warehouseId } : undefined,
    ),
  expiryAlerts: (params?: Record<string, unknown>) =>
    http.get<InventoryBatch[]>("/inventory/expiry-alerts", params),
  listLogs: (params?: Record<string, unknown>) => http.get<InventoryLog[]>("/inventory/logs", params),
};
