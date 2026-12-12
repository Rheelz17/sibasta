const password = document.getElementById("password");
const toggle = document.getElementById("loginPasswordToggle");

toggle.hidden = false;
toggle.addEventListener("click", () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    toggle.textContent = show ? "Sembunyikan" : "Lihat";
    toggle.setAttribute("aria-label", show ? "Sembunyikan kata sandi" : "Lihat kata sandi");
});
toggle.setAttribute("aria-label", "Lihat kata sandi");
