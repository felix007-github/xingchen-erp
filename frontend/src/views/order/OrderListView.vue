<template>
  <div class="page-card">
    <div class="page-toolbar">
      <div class="page-toolbar-left">
        <el-input v-model="keyword" placeholder="订单号 / 平台单号 / 收货人" clearable style="width: 220px" @keyup.enter="loadList" />
        <el-select v-model="shopFilter" placeholder="全部店铺" clearable style="width: 150px" @change="loadList">
          <el-option v-for="s in appStore.shops" :key="s.id" :label="s.shop_name" :value="s.id" />
        </el-select>
        <el-select v-model="statusFilter" placeholder="订单状态" clearable style="width: 120px" @change="loadList">
          <el-option v-for="(cfg, key) in ORDER_STATUS_MAP" :key="key" :label="cfg.label" :value="key" />
        </el-select>
        <el-checkbox v-model="includeBrush" @change="loadList">包含刷单</el-checkbox>
        <el-button type="primary" @click="loadList">查询</el-button>
      </div>
      <el-button type="primary" @click="openCreateDialog">新建销售订单（看底价加价）</el-button>
    </div>

    <el-table :data="orders" v-loading="loading" stripe size="small">
      <el-table-column prop="order_no" label="系统单号" min-width="155" class-name="mono" />
      <el-table-column label="类型" width="75">
        <template #default="{ row }">
          <el-tag :type="row.order_type === 'BRUSH' ? 'danger' : 'info'" size="small">
            {{ row.order_type === "BRUSH" ? "刷单" : "正常" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="shop_id" label="店铺ID" width="80" />
      <el-table-column prop="customer_id" label="客户ID" width="80" />
      <el-table-column prop="employee_id" label="销售ID" width="80" />
      <el-table-column label="实付金额" width="110" align="right">
        <template #default="{ row }">{{ formatMoney(row.pay_amount) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="95">
        <template #default="{ row }">
          <el-tag :type="ORDER_STATUS_MAP[row.order_status]?.type || 'info'" size="small">
            {{ ORDER_STATUS_MAP[row.order_status]?.label || row.order_status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="下单时间" width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="240" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row.id)">详情</el-button>
          <el-button
            v-if="row.order_status !== 'CANCELLED' && row.order_status !== 'FINISHED'"
            link
            type="success"
            size="small"
            @click="openShip(row)"
          >
            发货
          </el-button>
          <el-button v-if="row.order_status === 'DELIVERED'" link type="primary" size="small" @click="finishOrder(row.id)">
            完结
          </el-button>
          <el-button
            v-if="row.order_status === 'PENDING' || row.order_status === 'PAID'"
            link
            type="danger"
            size="small"
            @click="cancelOrder(row.id)"
          >
            取消
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="page-pagination">
      <el-pagination v-model:current-page="page" :page-size="20" :total="total" layout="total, prev, pager, next" @current-change="loadList" />
    </div>

    <!-- Create Order (Transparent Cost + Sales Self-Markup, Snapshot Only) -->
    <el-dialog v-model="createDialog" title="新建销售订单（查看实时底价 · 自主加价 · 固化快照）" width="880px">
      <el-form :model="orderForm" label-width="95px">
        <el-row :gutter="12">
          <el-col :span="8">
            <el-form-item label="来源店铺" required>
              <el-select v-model="orderForm.shop_id" style="width: 100%">
                <el-option v-for="s in appStore.shops" :key="s.id" :label="`${s.shop_name} (${s.platform})`" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="客户ID">
              <el-input-number v-model="orderForm.customer_id" :min="1" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="平台单号">
              <el-input v-model="orderForm.platform_order_no" placeholder="选填" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="订单类型">
          <el-radio-group v-model="orderForm.order_type">
            <el-radio value="NORMAL">正常订单</el-radio>
            <el-radio value="BRUSH">刷单（自动排除统计）</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-table :data="orderForm.items" size="small" border style="margin-bottom: 10px">
          <el-table-column label="选择原料 SKU（展示实时成本底价）" min-width="230">
            <template #default="{ row }">
              <el-select
                v-model="row.sku_id"
                filterable
                placeholder="选择SKU"
                style="width: 100%"
                @change="onSkuChange(row)"
              >
                <el-option
                  v-for="c in skuCatalog"
                  :key="c.sku_id"
                  :label="`${c.sku_code} · ${c.product_name}（底价 ¥${c.cost_price}）`"
                  :value="c.sku_id"
                />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="实时底价" width="115" align="right">
            <template #default="{ row }">
              <span style="color: #0f766e; font-weight: 600">{{ formatMoney(row.cost_preview) }}</span>
              <div style="font-size: 11px; color: #64748b">{{ row.cost_source || "NONE" }}</div>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="105">
            <template #default="{ row }">
              <el-input-number v-model="row.quantity" :min="0.01" size="small" controls-position="right" style="width: 85px" />
            </template>
          </el-table-column>
          <el-table-column label="加价 (+¥)" width="115">
            <template #default="{ row }">
              <el-input-number
                v-model="row.markup_amount"
                :step="10"
                :precision="2"
                size="small"
                controls-position="right"
                style="width: 95px"
                @change="onMarkupChange(row)"
              />
            </template>
          </el-table-column>
          <el-table-column label="成交单价 (¥)" width="125">
            <template #default="{ row }">
              <el-input-number
                v-model="row.unit_price"
                :min="0"
                :precision="2"
                size="small"
                controls-position="right"
                style="width: 105px"
                @change="onUnitPriceChange(row)"
              />
            </template>
          </el-table-column>
          <el-table-column label="行预估毛利" width="115" align="right">
            <template #default="{ row }">
              <span :style="{ color: lineProfit(row) < 0 ? '#dc2626' : '#0f766e', fontWeight: 600 }">
                {{ formatMoney(lineProfit(row)) }}
              </span>
              <div v-if="row.unit_price < row.cost_preview" style="font-size: 11px; color: #dc2626">
                低于成本价
              </div>
            </template>
          </el-table-column>
          <el-table-column width="54" align="center">
            <template #default="{ $index }">
              <el-button v-if="orderForm.items.length > 1" link type="danger" @click="orderForm.items.splice($index, 1)">删</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div style="display: flex; justify-content: space-between; align-items: center">
          <el-button size="small" @click="addOrderLine">+ 添加商品行</el-button>
          <div style="font-size: 13px">
            成交总额：<strong>{{ formatMoney(orderTotalAmount) }}</strong>
            <span style="margin-left: 16px">
              快照预估毛利：
              <strong :style="{ color: orderTotalProfit < 0 ? '#dc2626' : '#0f766e' }">
                {{ formatMoney(orderTotalProfit) }}
              </strong>
            </span>
          </div>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" @click="submitOrder">确认下单并固化成本快照</el-button>
      </template>
    </el-dialog>

    <!-- Ship Order Dialog (SELF FEFO / DROP_SHIP) -->
    <el-dialog v-model="shipDialog" title="订单发货（支持自仓 FEFO / 供应商代发）" width="500px">
      <el-form :model="shipForm" label-width="100px">
        <el-form-item label="发货方式">
          <el-radio-group v-model="shipForm.delivery_type">
            <el-radio value="SELF">自仓 FEFO 出库</el-radio>
            <el-radio value="DROP_SHIP">供应商代发</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="shipForm.delivery_type === 'SELF'" label="出库仓库" required>
          <el-select v-model="shipForm.warehouse_id" style="width: 100%">
            <el-option v-for="w in appStore.warehouses" :key="w.id" :label="w.warehouse_name" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-else label="代发供应商ID" required>
          <el-input-number v-model="shipForm.supplier_id" :min="1" style="width: 100%" />
        </el-form-item>
        <el-form-item label="物流公司"><el-input v-model="shipForm.logistics_company" placeholder="顺丰 / 德邦" /></el-form-item>
        <el-form-item label="快递单号"><el-input v-model="shipForm.tracking_no" /></el-form-item>
        <el-form-item label="物流成本"><el-input-number v-model="shipForm.shipping_cost" :min="0" :precision="2" style="width: 100%" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="shipDialog = false">取消</el-button>
        <el-button type="primary" @click="submitShip">确认发货</el-button>
      </template>
    </el-dialog>

    <!-- Order Detail Drawer -->
    <el-drawer v-model="detailDrawer" :title="`订单全链路详情 - ${activeOrder?.order_no || ''}`" size="740px">
      <div v-if="activeOrder">
        <el-descriptions :column="2" border size="small" style="margin-bottom: 16px">
          <el-descriptions-item label="系统单号">{{ activeOrder.order_no }}</el-descriptions-item>
          <el-descriptions-item label="订单状态">{{ ORDER_STATUS_MAP[activeOrder.order_status]?.label }}</el-descriptions-item>
          <el-descriptions-item label="实付金额">{{ formatMoney(activeOrder.pay_amount) }}</el-descriptions-item>
          <el-descriptions-item label="物流总成本">{{ formatMoney(activeOrder.shipping_cost) }}</el-descriptions-item>
          <el-descriptions-item label="下单成本快照总额">{{ formatMoney(activeOrder.snapshot_cost_total) }}</el-descriptions-item>
          <el-descriptions-item label="快照预估毛利">
            <strong style="color: #0f766e">{{ formatMoney(activeOrder.snapshot_profit_est) }}</strong>
          </el-descriptions-item>
          <el-descriptions-item label="收货人">{{ activeOrder.consignee || "-" }} {{ activeOrder.consignee_phone }}</el-descriptions-item>
          <el-descriptions-item label="归属销售ID">{{ activeOrder.employee_id || "未分配" }}</el-descriptions-item>
        </el-descriptions>

        <h4>商品明细（含固化成本快照）</h4>
        <el-table :data="activeOrder.items || []" size="small" stripe style="margin-bottom: 16px">
          <el-table-column prop="sku_id" label="SKU" width="70" />
          <el-table-column prop="quantity" label="数量" width="80" align="right" />
          <el-table-column label="成本快照" width="110" align="right">
            <template #default="{ row }">
              {{ formatMoney(row.cost_price_snapshot) }}
              <el-tag size="small" type="info" style="margin-left: 4px">{{ row.cost_source || "-" }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="成交单价" width="95" align="right">
            <template #default="{ row }">{{ formatMoney(row.unit_price) }}</template>
          </el-table-column>
          <el-table-column label="单价加价" width="95" align="right">
            <template #default="{ row }">{{ formatMoney(row.unit_markup) }}</template>
          </el-table-column>
          <el-table-column label="快照毛利" align="right">
            <template #default="{ row }">
              <strong style="color: #0f766e">{{ formatMoney(row.snapshot_line_profit) }}</strong>
            </template>
          </el-table-column>
        </el-table>

        <h4>发货记录 ({{ activeOrder.deliveries?.length || 0 }})</h4>
        <el-table :data="activeOrder.deliveries || []" size="small" stripe>
          <el-table-column prop="delivery_no" label="发货单号" class-name="mono" />
          <el-table-column prop="delivery_type" label="方式" width="95" />
          <el-table-column prop="tracking_no" label="单号" />
          <el-table-column prop="status" label="状态" width="85" />
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { orderApi } from "@/api/order";
import { fulfillmentApi } from "@/api/fulfillment";
import { productApi } from "@/api/product";
import { useAppStore } from "@/stores/app";
import type { OrderInfo, SkuCostItem } from "@/types/api";
import { formatDateTime, formatMoney, ORDER_STATUS_MAP } from "@/utils/format";
import { confirmAction } from "@/utils/confirm";

interface OrderLineDraft {
  sku_id: number | undefined;
  cost_preview: number;
  cost_source: string;
  quantity: number;
  markup_amount: number;
  unit_price: number;
}

const appStore = useAppStore();
const loading = ref(false);
const keyword = ref("");
const shopFilter = ref<number | undefined>(undefined);
const statusFilter = ref<string | undefined>(undefined);
const includeBrush = ref(false);
const page = ref(1);
const total = ref(0);
const orders = ref<OrderInfo[]>([]);

const createDialog = ref(false);
const skuCatalog = ref<SkuCostItem[]>([]);

function makeEmptyLine(): OrderLineDraft {
  return {
    sku_id: undefined,
    cost_preview: 0,
    cost_source: "",
    quantity: 1,
    markup_amount: 50,
    unit_price: 50,
  };
}

const orderForm = reactive({
  shop_id: undefined as number | undefined,
  customer_id: undefined as number | undefined,
  order_type: "NORMAL",
  platform_order_no: "",
  items: [makeEmptyLine()],
});

const orderTotalAmount = computed(() =>
  orderForm.items.reduce((acc, it) => acc + Number(it.quantity || 0) * Number(it.unit_price || 0), 0),
);
const orderTotalProfit = computed(() =>
  orderForm.items.reduce((acc, it) => acc + lineProfit(it), 0),
);

function lineProfit(row: OrderLineDraft): number {
  return (Number(row.unit_price || 0) - Number(row.cost_preview || 0)) * Number(row.quantity || 0);
}

function addOrderLine() {
  orderForm.items.push(makeEmptyLine());
}

function onSkuChange(row: OrderLineDraft) {
  const found = skuCatalog.value.find((c) => c.sku_id === row.sku_id);
  row.cost_preview = found ? Number(found.cost_price) : 0;
  row.cost_source = found ? found.cost_source : "NONE";
  row.unit_price = Number((row.cost_preview + Number(row.markup_amount || 0)).toFixed(2));
}

function onMarkupChange(row: OrderLineDraft) {
  row.unit_price = Number((row.cost_preview + Number(row.markup_amount || 0)).toFixed(2));
}

function onUnitPriceChange(row: OrderLineDraft) {
  row.markup_amount = Number((Number(row.unit_price || 0) - row.cost_preview).toFixed(2));
}

async function openCreateDialog() {
  skuCatalog.value = await productApi.listSkuCostCatalog();
  orderForm.items = [makeEmptyLine()];
  if (skuCatalog.value.length > 0) {
    orderForm.items[0].sku_id = skuCatalog.value[0].sku_id;
    onSkuChange(orderForm.items[0]);
  }
  createDialog.value = true;
}

const shipDialog = ref(false);
const shipForm = reactive({
  order_id: 0,
  delivery_type: "SELF",
  warehouse_id: undefined as number | undefined,
  supplier_id: undefined as number | undefined,
  logistics_company: "",
  tracking_no: "",
  shipping_cost: 0,
});

const detailDrawer = ref(false);
const activeOrder = ref<OrderInfo | null>(null);

async function loadList() {
  loading.value = true;
  try {
    const res = await orderApi.list({
      page: page.value,
      page_size: 20,
      keyword: keyword.value || undefined,
      shop_id: shopFilter.value,
      order_status: statusFilter.value,
      include_brush: includeBrush.value,
    });
    orders.value = res.items;
    total.value = res.pagination.total;
  } finally {
    loading.value = false;
  }
}

async function submitOrder() {
  const validItems = orderForm.items
    .filter((i) => i.sku_id)
    .map((i) => ({
      sku_id: i.sku_id,
      quantity: i.quantity,
      unit_price: i.unit_price,
    }));
  if (!validItems.length) {
    ElMessage.warning("请至少选择一个 SKU 商品");
    return;
  }
  await orderApi.create({
    shop_id: orderForm.shop_id,
    customer_id: orderForm.customer_id,
    order_type: orderForm.order_type,
    platform_order_no: orderForm.platform_order_no,
    items: validItems,
  });
  createDialog.value = false;
  ElMessage.success("销售订单已创建，成本快照已固化");
  await loadList();
}

function openShip(row: OrderInfo) {
  shipForm.order_id = row.id;
  shipForm.delivery_type = "SELF";
  shipForm.warehouse_id = appStore.warehouses[0]?.id;
  shipForm.supplier_id = undefined;
  shipForm.logistics_company = "";
  shipForm.tracking_no = "";
  shipForm.shipping_cost = 0;
  shipDialog.value = true;
}

async function submitShip() {
  await fulfillmentApi.shipOrder(shipForm);
  shipDialog.value = false;
  ElMessage.success("发货成功");
  await loadList();
}

async function openDetail(id: number) {
  activeOrder.value = await orderApi.get(id);
  detailDrawer.value = true;
}

async function finishOrder(id: number) {
  if (!(await confirmAction("确认将该订单标记为已完结？"))) return;
  await orderApi.finish(id);
  ElMessage.success("订单已完结");
  await loadList();
}

async function cancelOrder(id: number) {
  if (!(await confirmAction("确认取消该订单？取消后无法再发货。", "取消订单"))) return;
  await orderApi.cancel(id);
  ElMessage.success("订单已取消");
  await loadList();
}

onMounted(loadList);
</script>
