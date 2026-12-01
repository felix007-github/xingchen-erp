<template>
  <div class="page-card">
    <el-tabs v-model="activeTab">
      <!-- Payments -->
      <el-tab-pane label="收款流水" name="payments">
        <div class="page-toolbar">
          <el-button type="primary" @click="payDialog = true">登记收款</el-button>
        </div>
        <el-table :data="payments" stripe size="small">
          <el-table-column prop="pay_no" label="支付流水号" min-width="155" class-name="mono" />
          <el-table-column prop="order_id" label="订单ID" width="90" />
          <el-table-column label="金额" width="115" align="right">
            <template #default="{ row }">{{ formatMoney(row.pay_amount) }}</template>
          </el-table-column>
          <el-table-column prop="pay_method" label="支付方式" width="120" />
          <el-table-column label="支付时间" width="165">
            <template #default="{ row }">{{ formatDateTime(row.pay_time) }}</template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" />
        </el-table>
      </el-tab-pane>

      <!-- Refunds -->
      <el-tab-pane label="退款流水" name="refunds">
        <div class="page-toolbar">
          <el-button type="primary" @click="refundDialog = true">登记退款</el-button>
        </div>
        <el-table :data="refunds" stripe size="small">
          <el-table-column prop="refund_no" label="退款单号" min-width="155" class-name="mono" />
          <el-table-column prop="order_id" label="订单ID" width="90" />
          <el-table-column prop="return_id" label="退货单ID" width="90" />
          <el-table-column label="退款额" width="115" align="right">
            <template #default="{ row }">{{ formatMoney(row.refund_amount) }}</template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100" />
          <el-table-column label="完成时间" width="165">
            <template #default="{ row }">{{ formatDateTime(row.refund_time) }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- Brush Costs -->
      <el-tab-pane label="刷单费用结算" name="brush">
        <div class="page-toolbar">
          <el-button type="primary" @click="brushDialog = true">录入刷单费用</el-button>
        </div>
        <el-table :data="brushCosts" stripe size="small">
          <el-table-column prop="order_id" label="订单ID" width="90" />
          <el-table-column label="垫付本金" align="right">
            <template #default="{ row }">{{ formatMoney(row.principal_amount) }}</template>
          </el-table-column>
          <el-table-column label="佣金" align="right">
            <template #default="{ row }">{{ formatMoney(row.commission_amount) }}</template>
          </el-table-column>
          <el-table-column label="空包费" align="right">
            <template #default="{ row }">{{ formatMoney(row.shipping_cost) }}</template>
          </el-table-column>
          <el-table-column label="总费用" align="right">
            <template #default="{ row }">{{ formatMoney(row.total_cost) }}</template>
          </el-table-column>
          <el-table-column label="结算状态" width="95">
            <template #default="{ row }">
              <el-tag :type="row.pay_status === 1 ? 'success' : 'warning'" size="small">
                {{ row.pay_status === 1 ? "已结算" : "未结算" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="95">
            <template #default="{ row }">
              <el-button v-if="row.pay_status === 0" link type="success" size="small" @click="settleBrush(row.id)">结算</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <!-- Dialogs -->
    <el-dialog v-model="payDialog" title="登记订单收款" width="440px">
      <el-form :model="payForm" label-width="90px">
        <el-form-item label="订单ID" required><el-input-number v-model="payForm.order_id" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item label="收款金额" required><el-input-number v-model="payForm.pay_amount" :min="0.01" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="支付方式"><el-input v-model="payForm.pay_method" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="payForm.remark" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="payDialog = false">取消</el-button>
        <el-button type="primary" @click="submitPayment">确认收款</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="refundDialog" title="登记订单退款" width="440px">
      <el-form :model="refundForm" label-width="90px">
        <el-form-item label="订单ID" required><el-input-number v-model="refundForm.order_id" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item label="退货单ID"><el-input-number v-model="refundForm.return_id" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item label="退款金额" required><el-input-number v-model="refundForm.refund_amount" :min="0.01" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="refundForm.remark" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="refundDialog = false">取消</el-button>
        <el-button type="primary" @click="submitRefund">确认退款</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="brushDialog" title="录入刷单费用" width="440px">
      <el-form :model="brushForm" label-width="95px">
        <el-form-item label="刷单订单ID" required><el-input-number v-model="brushForm.order_id" :min="1" style="width: 100%" /></el-form-item>
        <el-form-item label="垫付本金"><el-input-number v-model="brushForm.principal_amount" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="刷单佣金"><el-input-number v-model="brushForm.commission_amount" :min="0" :precision="2" style="width: 100%" /></el-form-item>
        <el-form-item label="空包快递费"><el-input-number v-model="brushForm.shipping_cost" :min="0" :precision="2" style="width: 100%" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="brushDialog = false">取消</el-button>
        <el-button type="primary" @click="submitBrush">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { orderApi } from "@/api/order";
import type { BrushOrderCost, OrderPayment, Refund } from "@/types/api";
import { formatDateTime, formatMoney } from "@/utils/format";

const activeTab = ref("payments");
const payments = ref<OrderPayment[]>([]);
const refunds = ref<Refund[]>([]);
const brushCosts = ref<BrushOrderCost[]>([]);

const payDialog = ref(false);
const refundDialog = ref(false);
const brushDialog = ref(false);

const payForm = reactive({ order_id: 1, pay_amount: 1000, pay_method: "bank_transfer", remark: "" });
const refundForm = reactive({ order_id: 1, return_id: undefined as number | undefined, refund_amount: 100, remark: "" });
const brushForm = reactive({ order_id: 1, principal_amount: 100, commission_amount: 15, shipping_cost: 5 });

async function loadAll() {
  const [p, r, b] = await Promise.all([
    orderApi.listPayments({ page_size: 100 }),
    orderApi.listRefunds({ page_size: 100 }),
    orderApi.listBrushCosts({ page_size: 100 }),
  ]);
  payments.value = p.items;
  refunds.value = r.items;
  brushCosts.value = b.items;
}

async function submitPayment() {
  await orderApi.createPayment(payForm);
  payDialog.value = false;
  ElMessage.success("收款已登记");
  await loadAll();
}
async function submitRefund() {
  await orderApi.createRefund(refundForm);
  refundDialog.value = false;
  ElMessage.success("退款已登记");
  await loadAll();
}
async function submitBrush() {
  await orderApi.createBrushCost(brushForm);
  brushDialog.value = false;
  ElMessage.success("刷单费用已录入");
  await loadAll();
}
async function settleBrush(id: number) {
  await orderApi.settleBrushCost(id);
  ElMessage.success("已标记结算");
  await loadAll();
}

onMounted(loadAll);
</script>
