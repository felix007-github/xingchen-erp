import { http } from "@/utils/request";
import type { PaginatedData, Product, ProductSku, SkuCostItem } from "@/types/api";

export const productApi = {
  listSpus: (params?: Record<string, unknown>) =>
    http.get<PaginatedData<Product>>("/products/spus", params),
  getSpu: (id: number) => http.get<Product>(`/products/spus/${id}`),
  createSpu: (data: Record<string, unknown>) => http.post<Product>("/products/spus", data),
  updateSpu: (id: number, data: Record<string, unknown>) =>
    http.put<Product>(`/products/spus/${id}`, data),
  deleteSpu: (id: number) => http.delete(`/products/spus/${id}`),

  listSkus: (params?: Record<string, unknown>) =>
    http.get<PaginatedData<ProductSku>>("/products/skus", params),
  createSku: (data: Record<string, unknown>) => http.post<ProductSku>("/products/skus", data),
  updateSku: (id: number, data: Record<string, unknown>) =>
    http.put<ProductSku>(`/products/skus/${id}`, data),
  deleteSku: (id: number) => http.delete(`/products/skus/${id}`),

  listSkuCostCatalog: (params?: Record<string, unknown>) =>
    http.get<SkuCostItem[]>("/products/skus/cost-catalog", params),
  getSkuCostSnapshot: (skuId: number, warehouseId?: number) =>
    http.get<Pick<SkuCostItem, "sku_id" | "cost_price" | "cost_source" | "available_qty">>(
      `/products/skus/${skuId}/cost-snapshot`,
      warehouseId !== undefined ? { warehouse_id: warehouseId } : undefined,
    ),
};
