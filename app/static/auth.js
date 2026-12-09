// Runs before anything else: no valid token, no page. The server also checks every API call.
const AUTH_KEY = "boilerAuth";
function getAuth() {
  try {
    const a = JSON.parse(localStorage.getItem(AUTH_KEY));
    return a && a.token && Date.now() < a.expiresAt ? a : null;
  } catch { return null; }
}

// Go to the login page, but only once the server answers. After a PC suspend/resume the token
// has often expired while the network is still coming back; navigating then would leave the
// browser's "can't connect" error page in the tab, which needs a manual reload.
let loginPending = false;
function toLogin() {
  localStorage.removeItem(AUTH_KEY);
  if (loginPending) return;
  loginPending = true;
  const target = "/login?next=" + encodeURIComponent(location.pathname + location.search);
  let retryMs = 1000, timer = 0;
  const attempt = () => {
    clearTimeout(timer);
    fetch("/health", { cache: "no-store" })
      .then(r => { if (!r.ok) throw new Error(r.status); location.replace(target); })
      .catch(() => {
        showWaiting();
        timer = setTimeout(attempt, retryMs);
        retryMs = Math.min(retryMs * 2, 10000);
      });
  };
  addEventListener("online", attempt);
  attempt();
}

function showWaiting() {
  if (!document.body || document.getElementById("auth-wait")) return;
  const d = document.createElement("div");
  d.id = "auth-wait";
  d.setAttribute("role", "status");
  d.textContent = "Login expired. Waiting for the boiler Pi to answer, then going to the login page…";
  d.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:20;padding:6px 12px;text-align:center;"
    + "background:#fab219;color:#111;font:14px system-ui,sans-serif";
  document.body.prepend(d);
}

if (!getAuth()) toLogin();
