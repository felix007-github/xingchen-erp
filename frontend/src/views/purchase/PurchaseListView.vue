<template>
  <div class="page-card">
    <div class="page-toolbar">
      <div class="page-toolbar-left">
        <el-input v-model="keyword" placeholder="搜索采购单号" clearable style="width: 220px" @keyup.enter="loadList" />
        <el-select v-model="statusFilter" placeholder="入库状态" clearable style="width: 130px" @change="loadList">
          <el-option label="待入库" :value="1" />
          <el-option label="部分入库" :value="2" />
          <el-option label="全部入库" :value="3" />
          <el-option label="已取消" :value="4" />
        </el-select>
        <el-button type="primary" @click="loadList">查询</el-button>
      </div>
      <el-button type="primary" @click="createDialog = true">新建采购单</el-button>
    </div>

    <el-table :data="list" v-loading="loading" stripe size="small">
      <el-table-column prop="purchase_no" label="采购单号" min-width="155" class-name="mono" />
      <el-table-column prop="supplier_id" label="供应商ID" width="90" />
      <el-table-column prop="warehouse_id" label="目标仓库ID" width="100" />
      <el-table-column label="采购总额" width="115" align="right">
        <template #default="{ row }">{{ formatMoney(row.total_amount) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="PURCHASE_STATUS_MAP[row.status]?.type || 'info'" size="small">
            {{ PURCHASE_STATUS_MAP[row.status]?.label || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="expect_arrive_date" label="预计到货日" width="120" />
      <el-table-column label="操作" width="210" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row.id)">详情</el-button>
          <el-button v-if="row.status === 1 || row.status === 2" link type="success" size="small" @click="openReceive(row.id)">
            分批入库
          </el-button>
          <el-button v-if="row.status === 1" link type="danger" size="small" @click="cancelPo(row.id)">取消</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="page-pagination">
      <el-pagination v-model:current-page="page" :page-size="20" :total="total" layout="total, prev, pager, next" @current-change="loadList" />
    </div>

    <!-- Create PO -->
    <el-dialog v-model="createDialog" title="新建采购订单" width="600px">
      <el-form :model="poForm" label-width="100px">
        <el-form-item label="供应商ID" required><el-input-number v-model="poForm.supplier_id" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item label="入库仓库" required>
          <el-select v-model="poForm.warehouse_id" style="width: 100%">
            <el-option v-for="w in appStore.warehouses" :key="w.id" :label="w.warehouse_name" :value="w.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="预计到货日">
          <el-date-picker v-model="poForm.expect_arrive_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="采购明细">
          <div style="width: 100%; display: flex; flex-direction: column; gap: 8px">
            <div v-for="(it, idx) in poForm.items" :key="idx" style="display: flex; gap: 8px; align-items: center">
              <el-input-number v-model="it.sku_id" :min="1" placeholder="SKU ID" style="width: 120px" />
              <el-input-number v-model="it.quantity" :min="0.01" placeholder="数量" style="width: 130px" />
              <el-input-number v-model="it.unit_price" :min="0" :precision="2" placeholder="单价" style="width: 140px" />
              <el-button v-if="poForm.items.length > 1" link type="danger" @click="poForm.items.splice(idx, 1)">删</el-button>
            </div>
            <el-button size="small" @click="poForm.items.push({ sku_id: 1, quantity: 10, unit_price: 100 })">+ 添加原料行</el-button>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">创建采购单</el-button>
      </template>
    </el-dialog>

    <!-- Detail Drawer -->
    <el-drawer v-model="detailDrawer" :title="`采购单详情 - ${activePo?.purchase_no || ''}`" size="620px">
      <div v-if="activePo">
        <el-descriptions :column="2" border size="small" style="margin-bottom: 16px">
          <el-descriptions-item label="采购单号">{{ activePo.purchase_no }}</el-descriptions-item>
          <el-descriptions-item label="总金额">{{ formatMoney(activePo.total_amount) }}</el-descriptions-item>
          <el-descriptions-item label="供应商ID">{{ activePo.supplier_id }}</el-descriptions-item>
          <el-descriptions-item label="仓库ID">{{ activePo.warehouse_id }}</el-descriptions-item>
        </el-descriptions>
        <h4>采购明细</h4>
        <el-table :data="activePo.items || []" size="small" stripe>
          <el-table-column prop="id" label="明细ID" width="75" />
          <el-table-column prop="sku_id" label="SKU ID" width="85" />
          <el-table-column prop="quantity" label="采购量" align="right" />
          <el-table-column prop="inbound_qty" label="已入库" align="right" />
          <el-table-column prop="unit_price" label="单价" align="right" />
        </el-table>
      </div>
    </el-drawer>

    <!-- Receive Dialog -->
    <el-dialog v-model="receiveDialog" title="采购分批入库" width="540px">
      <el-form :model="recForm" label-width="100px">
        <el-form-item label="采购明细" required>
          <el-select v-model="recForm.purchase_item_id" style="width: 100%">
            <el-option
              v-for="it in activePo?.items || []"
              :key="it.id"
              :label="`明细#${it.id} (SKU:${it.sku_id} 待入:${Number(it.quantity) - Number(it.inbound_qty)})`"
              :value="it.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="本次入库量" required><el-input-number v-model="recForm.inbound_qty" :min="0.01" style="width: 100%" /></el-form-item>
        <el-form-item label="原料批次号" required><el-input v-model="recForm.batch_no" placeholder="如 LOT-20261201" /></el-form-item>
        <el-form-item label="保质期至">
          <el-date-picker v-model="recForm.expire_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="receiveDialog = false">取消</el-button>
        <el-button type="primary" @click="submitReceive">确认入库</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { purchaseApi } from "@/api/purchase";
import { useAppStore } from "@/stores/app";
import type { PurchaseOrder } from "@/types/api";
import { formatMoney, PURCHASE_STATUS_MAP } from "@/utils/format";
import { confirmAction } from "@/utils/confirm";

const appStore = useAppStore();
const loading = ref(false);
const keyword = ref("");
const statusFilter = ref<number | undefined>(undefined);
const page = ref(1);
const total = ref(0);
const list = ref<PurchaseOrder[]>([]);

const createDialog = ref(false);
const poForm = reactive({
  supplier_id: 1,
  warehouse_id: undefined as number | undefined,
  expect_arrive_date: undefined as string | undefined,
  items: [{ sku_id: 1, quantity: 10, unit_price: 100 }],
});

const detailDrawer = ref(false);
const receiveDialog = ref(false);
const activePo = ref<PurchaseOrder | null>(null);
const recForm = reactive({
  purchase_item_id: undefined as number | undefined,
  inbound_qty: 10,
  batch_no: "",
  expire_date: undefined as string | undefined,
});

async function loadList() {
  loading.value = true;
  try {
    const res = await purchaseApi.list({
      page: page.value,
      page_size: 20,
      keyword: keyword.value || undefined,
      status: statusFilter.value,
    });
    list.value = res.items;
    total.value = res.pagination.total;
  } finally {
    loading.value = false;
  }
}

async function submitCreate() {
  await purchaseApi.create(poForm);
  createDialog.value = false;
  ElMessage.success("采购单创建成功");
  await loadList();
}

async function openDetail(id: number) {
  activePo.value = await purchaseApi.get(id);
  detailDrawer.value = true;
}

async function openReceive(id: number) {
  activePo.value = await purchaseApi.get(id);
  const firstPending = activePo.value.items?.find((i) => Number(i.quantity) > Number(i.inbound_qty));
  recForm.purchase_item_id = firstPending?.id;
  recForm.inbound_qty = firstPending ? Number(firstPending.quantity) - Number(firstPending.inbound_qty) : 1;
  recForm.batch_no = "";
  receiveDialog.value = true;
}

async function submitReceive() {
  if (!activePo.value || !recForm.purchase_item_id) return;
  await purchaseApi.receive(activePo.value.id, { items: [recForm] });
  receiveDialog.value = false;
  ElMessage.success("采购入库成功");
  await loadList();
}

async function cancelPo(id: number) {
  if (!(await confirmAction("确认取消该采购单？", "取消采购单"))) return;
  await purchaseApi.cancel(id);
  ElMessage.success("采购单已取消");
  await loadList();
}

onMounted(loadList);
</script>
