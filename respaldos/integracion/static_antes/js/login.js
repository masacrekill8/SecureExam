
const loginForm = document.getElementById("login-form");
const loginButton = document.getElementById("login-button");
const loginStatus = document.getElementById("login-status");

const loginPanel = document.getElementById("login-panel");
const authenticatedPanel = document.getElementById("authenticated-panel");

const logoutButton = document.getElementById("logout-button");

let csrfToken = null;


async function refreshCsrfToken() {
    const response = await fetch("/api/auth/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: {
            "Accept": "application/json"
        }
    });

    const data = await response.json();

    if (!response.ok || !data.csrf_token) {
        throw new Error("No se pudo obtener el token de seguridad.");
    }

    csrfToken = data.csrf_token;
}


function showLogin(message = "") {
    authenticatedPanel.hidden = true;
    loginPanel.hidden = false;

    loginStatus.textContent = message;
}


function showAuthenticated(user) {
    loginPanel.hidden = true;
    authenticatedPanel.hidden = false;

    document.getElementById("user-name").textContent =
        `Nombre: ${user.name}`;

    document.getElementById("user-email").textContent =
        `Correo: ${user.email}`;

    document.getElementById("user-role").textContent =
        `Rol: ${user.role}`;
}


async function checkSession() {
    const response = await fetch("/api/auth/me", {
        credentials: "same-origin",
        cache: "no-store"
    });

    if (response.status === 401) {
        showLogin();
        return;
    }

    if (!response.ok) {
        throw new Error("No se pudo comprobar la sesión.");
    }

    const data = await response.json();

    showAuthenticated(data.user);
}


loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    loginButton.disabled = true;
    loginStatus.textContent = "Verificando credenciales...";

    try {
        if (!csrfToken) {
            await refreshCsrfToken();
        }

        const email = document.getElementById("email").value.trim();
        const password = document.getElementById("password").value;

        const response = await fetch("/api/auth/login", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRFToken": csrfToken
            },
            body: JSON.stringify({
                email,
                password
            })
        });

        const data = await response.json();

        if (!response.ok) {
            if (response.status === 400) {
                await refreshCsrfToken();
            }

            throw new Error(
                data.error || "No se pudo iniciar sesión."
            );
        }

        csrfToken = data.csrf_token;

        loginForm.reset();

        showAuthenticated(data.user);

    } catch (error) {
        loginStatus.textContent = error.message;
    } finally {
        loginButton.disabled = false;
    }
});


logoutButton.addEventListener("click", async () => {
    logoutButton.disabled = true;

    try {
        const response = await fetch("/api/auth/logout", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "X-CSRFToken": csrfToken,
                "Accept": "application/json"
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "No se pudo cerrar sesión.");
        }

        await refreshCsrfToken();

        showLogin("Sesión cerrada correctamente.");

    } catch (error) {
        alert(error.message);
    } finally {
        logoutButton.disabled = false;
    }
});


async function initialize() {
    try {
        await refreshCsrfToken();
        await checkSession();
    } catch (error) {
        showLogin("No se pudo conectar con el servidor.");
        console.error(error);
    }
}


initialize();
