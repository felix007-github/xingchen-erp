import { ElMessageBox } from "element-plus";

/**
 * Reusable confirmation prompt for destructive operations (delete / cancel / void / merge).
 * Returns true if confirmed, false if cancelled.
 */
export async function confirmAction(
  message: string,
  title = "确认操作",
): Promise<boolean> {
  try {
    await ElMessageBox.confirm(message, title, {
      confirmButtonText: "确认",
      cancelButtonText: "取消",
      type: "warning",
    });
    return true;
  } catch {
    return false;
  }
}
