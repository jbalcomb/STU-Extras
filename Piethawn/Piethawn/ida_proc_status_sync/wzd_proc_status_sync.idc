#include <idc.idc>

static log_line(handle, message)
{
  fprintf(handle, "%s\n", message);
}

static sync_completion(log_handle, old_name, desired_color)
{
  auto ea;
  auto current_color;
  ea = LocByName(old_name);
  if (ea == BADADDR) {
    Message("Missing symbol: %s\n", old_name);
    log_line(log_handle, form("missing,%s", old_name));
    return;
  }
  current_color = GetColor(ea, CIC_FUNC);
  if (current_color == desired_color) {
    log_line(log_handle, form("already-set,%s,%08X", old_name, current_color));
    return;
  }
  if (!SetColor(ea, CIC_FUNC, desired_color)) {
    Message("SetColor failed: %s\n", old_name);
    log_line(log_handle, form("setcolor-failed,%s,%08X,%08X", old_name, current_color, desired_color));
    return;
  }
  log_line(log_handle, form("updated,%s,%08X,%08X", old_name, current_color, desired_color));
}

static main()
{
  auto log_path;
  auto log_handle;
  auto update_count;
  update_count = 0;
  log_path = GetIdbPath() + ".completion-sync.log";
  log_handle = fopen(log_path, "w");
  if (log_handle == 0) {
    Warning("Could not open log file: %s", log_path);
    return;
  }
  Message("Applying completion color 00FFFF80 to WIZARDS...\n");
  log_line(log_handle, form("game,%s", "WIZARDS"));
  log_line(log_handle, form("completed_color,%s", "00FFFF80"));
  log_line(log_handle, form("update_count,%d", update_count));
  fclose(log_handle);
  Message("Wrote completion sync log to %s\n", log_path);
}
