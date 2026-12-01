<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-banner">
        <div class="badge">STARDUST BIOLOGY</div>
        <h1>星辰生物 B2B ERP</h1>
        <p>面向生物化妆品原料贸易的全链路多租户业务中台：支持多店铺抓单、FEFO 批次效期管控、跨店客户归并、自仓/代发双履约及净业绩核算。</p>
      </div>

      <div class="login-panel">
        <el-tabs v-model="activeTab" stretch>
          <el-tab-pane label="账号登录" name="login">
            <el-form :model="loginForm" label-position="top" @submit.prevent="handleLogin">
              <el-form-item label="公司编码" required>
                <el-input v-model="loginForm.company_code" placeholder="如 XC001" />
              </el-form-item>
              <el-form-item label="用户名" required>
                <el-input v-model="loginForm.username" placeholder="请输入用户名" />
              </el-form-item>
              <el-form-item label="密码" required>
                <el-input
                  v-model="loginForm.password"
                  type="password"
                  show-password
                  placeholder="请输入密码"
                />
              </el-form-item>
              <el-button
                type="primary"
                native-type="submit"
                :loading="loading"
                style="width: 100%; margin-top: 8px"
              >
                登录系统
              </el-button>
            </el-form>
          </el-tab-pane>

          <el-tab-pane label="初始化新租户" name="bootstrap">
            <el-form :model="bootForm" label-position="top" @submit.prevent="handleBootstrap">
              <el-form-item label="公司编码" required>
                <el-input v-model="bootForm.company_code" placeholder="如 XC001" />
              </el-form-item>
              <el-form-item label="公司全称" required>
                <el-input v-model="bootForm.company_name" placeholder="星辰生物科技有限公司" />
              </el-form-item>
              <el-form-item label="管理员账号" required>
                <el-input v-model="bootForm.username" placeholder="admin" />
              </el-form-item>
              <el-form-item label="管理员密码（至少6位）" required>
                <el-input v-model="bootForm.password" type="password" show-password />
              </el-form-item>
              <el-form-item label="管理员姓名">
                <el-input v-model="bootForm.employee_name" placeholder="系统管理员" />
              </el-form-item>
              <el-button
                type="primary"
                native-type="submit"
                :loading="loading"
                style="width: 100%; margin-top: 4px"
              >
                初始化租户并自动登录
              </el-button>
            </el-form>
          </el-tab-pane>
        </el-tabs>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { authApi } from "@/api/auth";
import { useAuthStore } from "@/stores/auth";

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();

const activeTab = ref("login");
const loading = ref(false);

const loginForm = reactive({
  company_code: "XC001",
  username: "admin",
  password: "",
});

const bootForm = reactive({
  company_code: "XC001",
  company_name: "星辰生物科技有限公司",
  username: "admin",
  password: "",
  employee_name: "系统管理员",
});

async function handleLogin() {
  if (!loginForm.company_code || !loginForm.username || !loginForm.password) {
    ElMessage.warning("请完整填写公司编码、用户名和密码");
    return;
  }
  loading.value = true;
  try {
    await authStore.login(loginForm.company_code, loginForm.username, loginForm.password);
    ElMessage.success("登录成功");
    const redirect = (route.query.redirect as string) || "/dashboard";
    router.replace(redirect);
  } finally {
    loading.value = false;
  }
}

async function handleBootstrap() {
  if (!bootForm.company_code || !bootForm.company_name || !bootForm.username || !bootForm.password) {
    ElMessage.warning("请填写完整初始化信息");
    return;
  }
  loading.value = true;
  try {
    await authApi.bootstrap(bootForm);
    await authStore.login(bootForm.company_code, bootForm.username, bootForm.password);
    ElMessage.success("租户初始化完成，已自动登录");
    router.replace("/dashboard");
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  background: radial-gradient(circle at top left, #134e4a, #0f172a 60%);
  padding: 20px;
}
.login-card {
  width: 820px;
  max-width: 100%;
  background: #ffffff;
  border-radius: 14px;
  overflow: hidden;
  display: grid;
  grid-template-columns: 1fr 1.05fr;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.35);
}
.login-banner {
  background: linear-gradient(160deg, #0f766e 0%, #0f172a 100%);
  color: #f8fafc;
  padding: 40px 32px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 14px;
}
.badge {
  display: inline-block;
  width: fit-content;
  font-size: 11px;
  letter-spacing: 0.14em;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(94, 234, 212, 0.18);
  color: #5eead4;
}
.login-banner h1 {
  margin: 0;
  font-size: 26px;
}
.login-banner p {
  margin: 0;
  line-height: 1.7;
  font-size: 13px;
  color: #cbd5e1;
}
.login-panel {
  padding: 32px 34px;
}
@media (max-width: 720px) {
  .login-card {
    grid-template-columns: 1fr;
  }
  .login-banner {
    display: none;
  }
}
</style>
