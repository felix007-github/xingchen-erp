<template>
  <div v-loading="loading">
    <div class="page-toolbar">
      <div class="page-toolbar-left">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          @change="loadAll"
        />
        <el-button type="primary" @click="loadAll">刷新看板</el-button>
      </div>
      <el-button @click="exportSalesPerf">
        <el-icon><Download /></el-icon>
        导出销售净业绩 Excel
      </el-button>
    </div>

    <div class="kpi-grid" v-if="summary">
      <div class="kpi-card">
        <span class="kpi-label">净销售额（扣退款/不含刷单）</span>
        <span class="kpi-value">{{ formatMoney(summary.net_sales) }}</span>
        <span class="kpi-sub">GMV {{ formatMoney(summary.gmv) }} · 退款 {{ formatMoney(summary.refund_amount) }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">商品毛利 / 毛利率</span>
        <span class="kpi-value">{{ formatMoney(summary.gross_profit) }}</span>
        <span class="kpi-sub">毛利率 {{ formatPercent(summary.gross_margin) }} · 成本 {{ formatMoney(summary.cogs) }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">预估净利（扣物流与刷单费）</span>
        <span class="kpi-value">{{ formatMoney(summary.net_profit_est) }}</span>
        <span class="kpi-sub">运费 {{ formatMoney(summary.shipping_cost) }} · 刷单费 {{ formatMoney(summary.brush_cost) }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">有效订单 / 客户复购率</span>
        <span class="kpi-value">{{ summary.order_count }} 单</span>
        <span class="kpi-sub">复购率 {{ formatPercent(summary.repurchase_rate) }}（{{ summary.repurchase_customers }}/{{ summary.active_customers }}）</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">打样转化率</span>
        <span class="kpi-value">{{ formatPercent(summary.sample_conversion_rate) }}</span>
        <span class="kpi-sub">转化 {{ summary.converted_samples }} / 总打样 {{ summary.total_samples }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">90天内临期/过期批次</span>
        <span class="kpi-value" :style="{ color: alerts.length ? '#dc2626' : '#0f766e' }">
          {{ alerts.length }} 批
        </span>
        <span class="kpi-sub">建议优先 FEFO 消化或折价处理</span>
      </div>
    </div>

    <el-row :gutter="16">
      <el-col :xs="24" :lg="12" style="margin-bottom: 16px">
        <div class="page-card">
          <h3 class="section-title">销售净业绩排行</h3>
          <el-table :data="salesPerf" size="small" stripe>
            <el-table-column prop="employee_name" label="销售员" min-width="90">
              <template #default="{ row }">{{ row.employee_name || "未分配" }}</template>
            </el-table-column>
            <el-table-column prop="order_count" label="订单" width="65" align="right" />
            <el-table-column label="净销售额" align="right" min-width="110">
              <template #default="{ row }">{{ formatMoney(row.net_sales_amount) }}</template>
            </el-table-column>
            <el-table-column label="毛利" align="right" min-width="105">
              <template #default="{ row }">{{ formatMoney(row.gross_profit) }}</template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>

      <el-col :xs="24" :lg="12" style="margin-bottom: 16px">
        <div class="page-card">
          <h3 class="section-title">SKU 动销排行 TOP 10</h3>
          <el-table :data="skuVelocity" size="small" stripe>
            <el-table-column prop="sku_code" label="SKU编码" min-width="110" class-name="mono" />
            <el-table-column prop="product_name" label="原料名称" min-width="130" show-overflow-tooltip />
            <el-table-column prop="total_qty" label="销量" width="80" align="right" />
            <el-table-column label="销售额" align="right" min-width="105">
              <template #default="{ row }">{{ formatMoney(row.sales_amount) }}</template>
            </el-table-column>
          </el-table>
        </div>
      </el-col>
    </el-row>

    <div class="page-card">
      <h3 class="section-title">原料效期预警（90天内到期或已过期）</h3>
      <el-table :data="alerts" size="small" stripe>
        <el-table-column prop="batch_no" label="批次号" min-width="140" class-name="mono" />
        <el-table-column prop="sku_id" label="SKU ID" width="90" />
        <el-table-column prop="warehouse_id" label="仓库ID" width="90" />
        <el-table-column prop="available_qty" label="可用库存" width="110" align="right" />
        <el-table-column prop="expire_date" label="到期日" width="120" />
        <el-table-column label="剩余天数" width="120">
          <template #default="{ row }">
            <el-tag :type="row.is_expired ? 'danger' : 'warning'" size="small">
              {{ row.is_expired ? `已过期 ${Math.abs(row.days_remaining)} 天` : `剩 ${row.days_remaining} 天` }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { reportApi } from "@/api/report";
import { orderApi } from "@/api/order";
import { inventoryApi } from "@/api/inventory";
import type {
  DashboardSummary,
  InventoryBatch,
  SalesPerformanceRow,
  SkuVelocityRow,
} from "@/types/api";
import { formatMoney, formatPercent } from "@/utils/format";

const loading = ref(false);
const dateRange = ref<[string, string] | null>(null);
const summary = ref<DashboardSummary | null>(null);
const salesPerf = ref<SalesPerformanceRow[]>([]);
const skuVelocity = ref<SkuVelocityRow[]>([]);
const alerts = ref<InventoryBatch[]>([]);

async function loadAll() {
  loading.value = true;
  const params = dateRange.value
    ? { start_date: dateRange.value[0], end_date: dateRange.value[1] }
    : undefined;
  try {
    const [dash, perf, vel, exp] = await Promise.all([
      reportApi.dashboard(params),
      orderApi.salesPerformance(params),
      reportApi.skuVelocity({ ...(params || {}), limit: 10 }),
      inventoryApi.expiryAlerts({ warning_days: 90 }),
    ]);
    summary.value = dash;
    salesPerf.value = perf;
    skuVelocity.value = vel;
    alerts.value = exp;
  } finally {
    loading.value = false;
  }
}

async function exportSalesPerf() {
  await reportApi.exportSalesPerformance();
}

onMounted(loadAll);
</script>

<style scoped>
.section-title {
  margin: 0 0 12px;
  font-size: 15px;
  font-weight: 600;
}
</style>
