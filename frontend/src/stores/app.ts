import { defineStore } from "pinia";
import { ref } from "vue";
import { orgApi } from "@/api/org";
import type { Employee, Shop, Warehouse } from "@/types/api";

export const useAppStore = defineStore("app", () => {
  const sidebarCollapsed = ref(false);
  const shops = ref<Shop[]>([]);
  const warehouses = ref<Warehouse[]>([]);
  const employees = ref<Employee[]>([]);

  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }

  async function loadBaseOptions() {
    const [shopList, whList, empList] = await Promise.all([
      orgApi.listShops(),
      orgApi.listWarehouses(),
      orgApi.listEmployees(),
    ]);
    shops.value = shopList;
    warehouses.value = whList;
    employees.value = empList;
  }

  return { sidebarCollapsed, shops, warehouses, employees, toggleSidebar, loadBaseOptions };
});
