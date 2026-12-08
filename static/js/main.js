// MediCare Smart - Client-side UI helpers

document.addEventListener("DOMContentLoaded", () => {
  const menuBtn = document.getElementById("menuToggle");
  const sidebar = document.getElementById("sidebar");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }
});

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("open");
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove("open");
}

function togglePassword() {
  const pwd = document.getElementById("passwordInput");
  if (!pwd) return;
  pwd.type = pwd.type === "password" ? "text" : "password";
}

function fillDemoCredentials(username, password) {
  const u = document.getElementById("usernameInput");
  const p = document.getElementById("passwordInput");
  if (u) u.value = username;
  if (p) p.value = password;
}
