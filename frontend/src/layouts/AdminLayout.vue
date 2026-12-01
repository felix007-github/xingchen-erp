<template>
  <el-container class="admin-shell">
    <el-aside :width="appStore.sidebarCollapsed ? '64px' : '228px'" class="admin-aside">
      <div class="brand">
        <div class="brand-dot">星</div>
        <span v-if="!appStore.sidebarCollapsed" class="brand-name">星辰生物 ERP</span>
      </div>

      <el-menu
        :default-active="route.path"
        :collapse="appStore.sidebarCollapsed"
        router
        background-color="#0f172a"
        text-color="#cbd5e1"
        active-text-color="#5eead4"
        class="admin-menu"
      >
        <el-menu-item v-for="item in menuItems" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container class="admin-main-wrap">
      <el-header class="admin-header">
        <div class="header-left">
          <el-button text @click="appStore.toggleSidebar">
            <el-icon :size="18">
              <Expand v-if="appStore.sidebarCollapsed" />
              <Fold v-else />
            </el-icon>
          </el-button>
          <span class="page-title">{{ route.meta.title || "控制台" }}</span>
        </div>

        <div class="header-right">
          <el-tag type="info" effect="plain" size="small">
            {{ authStore.user?.company_name || `租户 #${authStore.user?.company_id}` }}
          </el-tag>
          <el-tag type="success" effect="light" size="small">
            权限: {{ scopeLabel(authStore.user?.data_scope) }}
          </el-tag>
          <el-dropdown @command="onUserCommand">
            <span class="user-trigger">
              <el-icon><User /></el-icon>
              <span>{{ authStore.user?.username || "用户" }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="refresh">刷新基础数据</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="admin-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { useAuthStore } from "@/stores/auth";
import { useAppStore } from "@/stores/app";

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const appStore = useAppStore();

const menuItems = [
  { path: "/dashboard", title: "经营看板", icon: "DataAnalysis" },
  { path: "/orders", title: "销售订单", icon: "Tickets" },
  { path: "/fulfillment", title: "发退货与打样", icon: "Van" },
  { path: "/inventory", title: "批次库存与效期", icon: "Box" },
  { path: "/purchases", title: "采购管理", icon: "ShoppingCart" },
  { path: "/customers", title: "客户管理", icon: "UserFilled" },
  { path: "/suppliers", title: "供应商与报价", icon: "OfficeBuilding" },
  { path: "/products", title: "原料商品库", icon: "Goods" },
  { path: "/finance", title: "财务收退与刷单", icon: "Wallet" },
  { path: "/org", title: "组织店铺与字典", icon: "Setting" },
  { path: "/system/rbac", title: "账号权限与审计", icon: "Lock" },
];

function scopeLabel(scope?: string): string {
  if (scope === "COMPANY") return "全公司";
  if (scope === "SHOP") return "本店铺";
  return "仅本人";
}

async function onUserCommand(cmd: string) {
  if (cmd === "logout") {
    authStore.logout();
    router.replace("/login");
  } else if (cmd === "refresh") {
    await appStore.loadBaseOptions();
    ElMessage.success("基础字典与店铺/仓库缓存已刷新");
  }
}

onMounted(() => {
  appStore.loadBaseOptions().catch(() => {});
});
</script>

<style scoped>
.admin-shell {
  height: 100vh;
}
.admin-aside {
  background: var(--xc-sidebar-bg);
  transition: width 0.2s ease;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.brand {
  height: 56px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.brand-dot {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: linear-gradient(135deg, #14b8a6, #0f766e);
  color: #fff;
  font-weight: 700;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}
.brand-name {
  color: #f8fafc;
  font-size: 15px;
  font-weight: 600;
  white-space: nowrap;
}
.admin-menu {
  border-right: none;
  flex: 1;
  overflow-y: auto;
}
.admin-header {
  height: 56px;
  background: #ffffff;
  border-bottom: 1px solid var(--xc-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
}
.header-left,
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.page-title {
  font-size: 16px;
  font-weight: 600;
}
.user-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  font-size: 14px;
  color: var(--xc-text);
}
.admin-main-wrap {
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.admin-content {
  padding: 18px 20px;
  overflow-y: auto;
}
</style>
