<script>
document.addEventListener("DOMContentLoaded", function() {
  const sidebar = document.getElementById("sidebar");
  const resizer = document.getElementById("resizer");
  if (!sidebar || !resizer) return;

  const savedWidth = localStorage.getItem("pdoc3_sidebar_width");
  if (savedWidth) {
    sidebar.style.width = savedWidth + "px";
  }

  let isResizing = false;
  resizer.addEventListener("mousedown", function(e) {
    isResizing = true;
    resizer.classList.add("dragging");
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  });

  document.addEventListener("mousemove", function(e) {
    if (!isResizing) return;
    const newWidth = Math.max(150, Math.min(e.clientX, window.innerWidth * 0.6));
    sidebar.style.width = newWidth + "px";
    localStorage.setItem("pdoc3_sidebar_width", newWidth);
  });

  document.addEventListener("mouseup", function() {
    if (isResizing) {
      isResizing = false;
      resizer.classList.remove("dragging");
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    }
  });
});
</script>
