const menuToggle = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#main-nav");

if (menuToggle && navigation) {
    menuToggle.addEventListener("click", () => {
        const isOpen = navigation.classList.toggle("is-open");
        menuToggle.classList.toggle("is-open", isOpen);
        menuToggle.setAttribute("aria-expanded", String(isOpen));
    });

    navigation.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
            navigation.classList.remove("is-open");
            menuToggle.classList.remove("is-open");
            menuToggle.setAttribute("aria-expanded", "false");
        });
    });
}

const token = localStorage.getItem("repairfind_token");
const authHeaders = token ? { "Authorization": `Bearer ${token}` } : {};
const formatPrice = (value) => new Intl.NumberFormat("ru-RU").format(Number(value) || 0) + " ₸";
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[character]));

function showToast(message, isError = false) {
    const region = document.querySelector("#toast-region");
    if (!region) return;
    const toast = document.createElement("div");
    toast.className = "toast" + (isError ? " error" : "");
    toast.textContent = message;
    region.appendChild(toast);
    window.setTimeout(() => {
        toast.classList.add("is-leaving");
        window.setTimeout(() => toast.remove(), 180);
    }, 3200);
}

const backToTop = document.querySelector(".back-to-top");
if (backToTop) {
    window.addEventListener("scroll", () => {
        backToTop.classList.toggle("is-visible", window.scrollY > 500);
    }, { passive: true });
    backToTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
}

const catalogSort = document.querySelector("#catalog-sort");
const catalogList = document.querySelector("#catalog-list");
if (catalogSort && catalogList) {
    catalogSort.addEventListener("change", () => {
        const cards = [...catalogList.querySelectorAll(".spec")];
        cards.sort((a, b) => {
            if (catalogSort.value === "price-asc") return Number(a.dataset.price) - Number(b.dataset.price);
            if (catalogSort.value === "price-desc") return Number(b.dataset.price) - Number(a.dataset.price);
            if (catalogSort.value === "name") return a.dataset.name.localeCompare(b.dataset.name, "ru");
            return Number(b.dataset.rating) - Number(a.dataset.rating);
        });
        cards.forEach((card) => catalogList.appendChild(card));
        showToast("Каталог отсортирован");
    });
}

const searchForm = document.querySelector("#main-search");
if (searchForm) {
    searchForm.addEventListener("submit", () => {
        const button = searchForm.querySelector('button[type="submit"]');
        if (button) {
            button.disabled = true;
            button.textContent = "Ищем…";
        }
    });
}

const accountLink = document.querySelector(".nav .login");
if (token && accountLink) {
    accountLink.textContent = "Мой профиль";
    accountLink.href = "/profile";
    accountLink.classList.add("account-link");
    fetch("/auth/me", { headers: authHeaders })
        .then((response) => {
            if (!response.ok) throw new Error("Не удалось проверить роль пользователя");
            return response.json();
        })
        .then((user) => {
            if (user?.role === "admin") document.querySelector("#admin-nav-link").hidden = false;
        })
        .catch((error) => showToast(error.message, true));
}

function setMessage(element, message, success = false) {
    if (!element) return;
    element.textContent = message;
    element.className = "form-message " + (success ? "success" : "error");
}

async function downloadPrivateFile(url) {
    const response = await fetch(url, { headers: authHeaders });
    if (!response.ok) throw new Error("Не удалось открыть документ. Проверьте вход в аккаунт.");
    const objectUrl = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = objectUrl;
    const disposition = response.headers.get("content-disposition") || "";
    const filename = disposition.match(/filename="?([^";]+)"?/i);
    link.download = filename ? filename[1] : "certificate";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

const loginForm = document.querySelector("#login-form");
if (loginForm) {
    const loginMessage = document.querySelector("#login-message");
    const submitLogin = async (username, password, redirectUrl = "/cart", activeButton = null) => {
        const submit = activeButton || loginForm.querySelector('button[type="submit"]');
        const originalText = submit ? submit.textContent : "";
        if (submit) {
            submit.disabled = true;
            submit.textContent = "Входим…";
        }
        try {
            const response = await fetch("/auth/login", {
                method: "POST",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: new URLSearchParams({ username, password })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось войти");
            localStorage.setItem("repairfind_token", data.access_token);
            setMessage(loginMessage, "Вход выполнен. Перенаправляем…", true);
            setTimeout(() => window.location.href = redirectUrl, 400);
        } catch (error) {
            setMessage(loginMessage, error.message);
            if (submit) {
                submit.disabled = false;
                submit.textContent = originalText;
            }
        }
    };

    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const formData = new FormData(loginForm);
        await submitLogin(formData.get("username"), formData.get("password"));
    });

    loginForm.querySelectorAll(".demo-login-btn").forEach((button) => {
        button.addEventListener("click", async () => {
            await submitLogin(
                button.dataset.email,
                button.dataset.password,
                button.dataset.redirect || "/",
                button
            );
        });
    });
}

const registerForm = document.querySelector("#register-form");
if (registerForm) {
    const roleSelect = document.querySelector("#register-role");
    const specialistFields = registerForm.querySelector(".specialist-register-fields");
    const updateSpecialistFields = () => {
        specialistFields.hidden = roleSelect.value !== "specialist";
    };
    roleSelect.addEventListener("change", updateSpecialistFields);
    updateSpecialistFields();

    registerForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const message = document.querySelector("#register-message");
        const submit = registerForm.querySelector("button");
        submit.disabled = true;
        submit.textContent = "Создаём аккаунт…";
        const formData = new FormData(registerForm);
        const payload = Object.fromEntries(formData.entries());
        if (payload.experience_years !== undefined) {
            payload.experience_years = Number(payload.experience_years) || 0;
        }
        payload.public_phone = formData.has("public_phone");
        try {
            const response = await fetch("/auth/register", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось создать аккаунт");
            setMessage(message, "Аккаунт создан. Перенаправляем к входу…", true);
            setTimeout(() => window.location.href = "/login", 700);
        } catch (error) {
            setMessage(message, error.message);
        } finally {
            submit.disabled = false;
            submit.textContent = "Создать аккаунт";
        }
    });
}

const profileForm = document.querySelector("#profile-form");
if (profileForm) {
    const message = document.querySelector("#profile-message");
    const specialistFields = profileForm.querySelector(".specialist-profile-fields");
    const avatar = document.querySelector("#profile-avatar");
    const avatarPlaceholder = document.querySelector("#profile-avatar-placeholder");
    const publicProfileLink = document.querySelector("#public-profile-link");
    const certificateManager = document.querySelector("#certificate-manager");
    const certificateForm = document.querySelector("#certificate-form");
    const certificateList = document.querySelector("#certificate-list");
    const certificateMessage = document.querySelector("#certificate-message");

    async function loadCertificates() {
        try {
            const response = await fetch("/profile/certificates", { headers: authHeaders });
            const certificates = await response.json();
            if (!response.ok) throw new Error(certificates.detail || "Не удалось загрузить сертификаты");
            const statusNames = { pending: "На проверке", approved: "Подтверждён", rejected: "Отклонён" };
            certificateList.innerHTML = certificates.length
                ? certificates.map((certificate) => `
                    <article class="certificate-item">
                        <div><strong>${escapeHtml(certificate.title)}</strong><span>${escapeHtml(certificate.issuer || "Организация не указана")}</span>
                            <small class="certificate-status ${escapeHtml(certificate.status)}">${escapeHtml(statusNames[certificate.status] || certificate.status)}</small>
                            ${certificate.rejection_reason ? `<p class="form-message error">${escapeHtml(certificate.rejection_reason)}</p>` : ""}
                        </div>
                        <div class="certificate-actions"><button class="btn btn-light certificate-download" type="button" data-url="/profile/certificates/${certificate.id}/file">Открыть файл</button>
                            <button class="btn btn-light certificate-delete" type="button" data-id="${certificate.id}">Удалить</button></div>
                    </article>
                `).join("")
                : `<div class="empty"><p>Вы ещё не добавили сертификаты.</p></div>`;
            certificateList.querySelectorAll(".certificate-delete").forEach((button) => {
                button.addEventListener("click", async () => {
                    if (!window.confirm("Удалить этот документ?")) return;
                    try {
                        const removeResponse = await fetch(`/profile/certificates/${button.dataset.id}`, {
                            method: "DELETE", headers: authHeaders
                        });
                        if (!removeResponse.ok) {
                            const error = await removeResponse.json();
                            throw new Error(error.detail || "Не удалось удалить сертификат");
                        }
                        await loadCertificates();
                        showToast("Сертификат удалён");
                    } catch (error) {
                        showToast(error.message, true);
                    }
                });
            });
            certificateList.querySelectorAll(".certificate-download").forEach((button) => {
                button.addEventListener("click", async () => {
                    try {
                        await downloadPrivateFile(button.dataset.url);
                    } catch (error) {
                        showToast(error.message, true);
                    }
                });
            });
        } catch (error) {
            certificateList.innerHTML = `<div class="empty"><p>${escapeHtml(error.message)}</p></div>`;
        }
    }

    async function loadProfile() {
        if (!token) {
            setMessage(message, "Войдите в аккаунт, чтобы открыть профиль.");
            profileForm.querySelectorAll("input, textarea, button").forEach((field) => field.disabled = true);
            return;
        }
        try {
            const response = await fetch("/profile/me", { headers: authHeaders });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось загрузить профиль");
            profileForm.elements.full_name.value = data.full_name || "";
            profileForm.elements.phone.value = data.phone || "";
            document.querySelector("#profile-email").value = data.email || "";
            document.querySelector("#profile-name").textContent = data.full_name;
            const roleNames = {
                admin: "Администратор",
                specialist: "Профиль специалиста",
                client: "Профиль клиента"
            };
            document.querySelector("#profile-role").textContent = roleNames[data.role] || "Профиль";
            if (data.role === "specialist") {
                specialistFields.hidden = false;
                ["city", "specialties", "experience_years", "education", "work_schedule", "bio"].forEach((field) => {
                    profileForm.elements[field].value = data[field] ?? "";
                });
                profileForm.elements.public_phone.checked = Boolean(data.public_phone);
                publicProfileLink.href = `/specialists/${data.id}`;
                publicProfileLink.hidden = false;
                certificateManager.hidden = false;
                loadCertificates();
            }
            if (data.avatar_url) {
                avatar.src = data.avatar_url;
                avatar.hidden = false;
                avatarPlaceholder.hidden = true;
            }
        } catch (error) {
            setMessage(message, error.message);
        }
    }

    profileForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = profileForm.querySelector('button[type="submit"]');
        submit.disabled = true;
        try {
            const formData = new FormData(profileForm);
            const payload = Object.fromEntries(formData.entries());
            payload.experience_years = Number(payload.experience_years) || 0;
            payload.public_phone = formData.has("public_phone");
            const response = await fetch("/profile/me", {
                method: "PATCH",
                headers: { ...authHeaders, "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось сохранить профиль");
            document.querySelector("#profile-name").textContent = data.full_name;
            setMessage(message, "Изменения сохранены.", true);
        } catch (error) {
            setMessage(message, error.message);
        } finally {
            submit.disabled = false;
        }
    });

    certificateForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = certificateForm.querySelector('button[type="submit"]');
        submit.disabled = true;
        try {
            const response = await fetch("/profile/certificates", {
                method: "POST",
                headers: authHeaders,
                body: new FormData(certificateForm)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось загрузить сертификат");
            certificateForm.reset();
            setMessage(certificateMessage, "Документ отправлен на проверку.", true);
            await loadCertificates();
        } catch (error) {
            setMessage(certificateMessage, error.message);
        } finally {
            submit.disabled = false;
        }
    });

    const avatarForm = document.querySelector("#avatar-form");
    avatarForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const avatarMessage = document.querySelector("#avatar-message");
        const fileInput = document.querySelector("#avatar-file");
        if (!fileInput.files.length) {
            setMessage(avatarMessage, "Сначала выберите файл изображения.");
            return;
        }
        const upload = new FormData();
        upload.append("image", fileInput.files[0]);
        const submit = avatarForm.querySelector('button[type="submit"]');
        submit.disabled = true;
        try {
            const response = await fetch("/profile/avatar", {
                method: "POST",
                headers: authHeaders,
                body: upload
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось загрузить фото");
            avatar.src = data.avatar_url;
            avatar.hidden = false;
            avatarPlaceholder.hidden = true;
            setMessage(avatarMessage, "Фото профиля обновлено.", true);
        } catch (error) {
            setMessage(avatarMessage, error.message);
        } finally {
            submit.disabled = false;
        }
    });

    document.querySelector("#logout-button").addEventListener("click", () => {
        localStorage.removeItem("repairfind_token");
        window.location.href = "/";
    });
    loadProfile();
}

const addToCartButton = document.querySelector(".add-to-cart");
if (addToCartButton) {
    addToCartButton.addEventListener("click", async () => {
        if (!token) {
            window.location.href = "/login";
            return;
        }
        addToCartButton.disabled = true;
        try {
            const response = await fetch("/cart/", {
                method: "POST",
                headers: { ...authHeaders, "Content-Type": "application/json" },
                body: JSON.stringify({ service_id: Number(addToCartButton.dataset.serviceId), quantity: 1 })
            });
            if (!response.ok) throw new Error("Не удалось добавить услугу");
            addToCartButton.textContent = "Добавлено в корзину";
            addToCartButton.classList.add("success-button");
            updateCartCount();
            showToast("Услуга добавлена в корзину");
        } catch (error) {
            addToCartButton.textContent = error.message;
            showToast(error.message, true);
        }
    });
}

async function updateCartCount() {
    const count = document.querySelector("#cart-count");
    if (!count || !token) return;
    try {
        const response = await fetch("/cart/", { headers: authHeaders });
        if (!response.ok) return;
        const items = await response.json();
        count.textContent = items.reduce((sum, item) => sum + item.quantity, 0);
    } catch (_) {}
}
updateCartCount();

const cartItemsContainer = document.querySelector("#cart-items");
if (cartItemsContainer) {
    async function loadCart() {
        if (!token) {
            cartItemsContainer.innerHTML = `<div class="empty-account"><h2>Войдите в аккаунт</h2><p>Чтобы просматривать корзину, войдите в личный кабинет.</p><a class="btn" href="/login">Войти</a></div>`;
            document.querySelector("#order-summary").style.display = "none";
            return;
        }
        try {
            const response = await fetch("/cart/", { headers: authHeaders });
            if (!response.ok) throw new Error("Не удалось загрузить корзину");
            const items = await response.json();
            if (!items.length) {
                cartItemsContainer.innerHTML = `<div class="empty-account"><h2>Корзина пуста</h2><p>Добавьте подходящую услугу из каталога.</p><a class="btn" href="/">Перейти в каталог</a></div>`;
                document.querySelector("#order-summary").style.display = "none";
                return;
            }
            let total = 0;
            cartItemsContainer.innerHTML = items.map((item) => {
                total += Number(item.service_price) * item.quantity;
                return `<article class="cart-item" data-item-id="${item.id}">
                    <div class="cart-item-icon">R</div>
                    <div class="cart-item-info"><h3>${item.service_title || "Услуга"}</h3><span>Количество: ${item.quantity}</span></div>
                    <strong>${formatPrice(Number(item.service_price) * item.quantity)}</strong>
                    <button type="button" class="remove-item" aria-label="Удалить">×</button>
                </article>`;
            }).join("");
            document.querySelector("#cart-total").textContent = formatPrice(total);
            document.querySelectorAll(".remove-item").forEach((button) => {
                button.addEventListener("click", async () => {
                    const item = button.closest(".cart-item");
                    await fetch(`/cart/${item.dataset.itemId}`, { method: "DELETE", headers: authHeaders });
                    loadCart();
                });
            });
        } catch (error) {
            cartItemsContainer.innerHTML = `<div class="empty-account"><h2>Ошибка</h2><p>${error.message}</p></div>`;
        }
    }

    const checkoutButton = document.querySelector("#checkout-button");
    const checkoutModal = document.querySelector("#checkout-modal");
    const checkoutForm = document.querySelector("#checkout-form");
    checkoutButton?.addEventListener("click", () => {
        if (typeof checkoutModal?.showModal === "function") {
            checkoutModal.showModal();
            checkoutModal.querySelector("input")?.focus();
        }
    });
    checkoutModal?.querySelector(".modal-close")?.addEventListener("click", () => checkoutModal.close());
    checkoutModal?.addEventListener("click", (event) => {
        if (event.target === checkoutModal) checkoutModal.close();
    });
    checkoutForm?.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submit = document.querySelector("#checkout-submit");
        const message = document.querySelector("#checkout-message");
        const formData = new FormData(checkoutForm);
        submit.disabled = true;
        submit.textContent = "Оформляем…";
        try {
            const response = await fetch("/orders/", {
                method: "POST",
                headers: { ...authHeaders, "Content-Type": "application/json" },
                body: JSON.stringify({
                    address: formData.get("address"),
                    comment: formData.get("comment") || ""
                })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Не удалось оформить заявку");
            showToast("Заявка успешно оформлена");
            window.location.href = "/orders";
        } catch (error) {
            setMessage(message, error.message);
        } finally {
            submit.disabled = false;
            submit.textContent = "Подтвердить заявку";
        }
    });
    loadCart();
}

const ordersContainer = document.querySelector("#orders-list");
if (ordersContainer) {
    async function loadOrders() {
        if (!token) {
            ordersContainer.innerHTML = `<div class="empty-account"><h2>Войдите в аккаунт</h2><p>Чтобы просматривать заявки, войдите в личный кабинет.</p><a class="btn" href="/login">Войти</a></div>`;
            return;
        }
        try {
            const response = await fetch("/orders/", { headers: authHeaders });
            if (!response.ok) throw new Error("Не удалось загрузить заявки");
            const orders = await response.json();
            const reviewsResponse = await fetch("/reviews/mine", { headers: authHeaders });
            if (!reviewsResponse.ok) throw new Error("Не удалось загрузить ваши отзывы");
            const reviews = await reviewsResponse.json();
            const reviewed = new Set(reviews.map((review) => `${review.order_id}:${review.service_id}`));
            if (!orders.length) {
                ordersContainer.innerHTML = `<div class="empty-account"><h2>Заявок пока нет</h2><p>Выберите услугу и оформите первую заявку.</p><a class="btn" href="/">Перейти в каталог</a></div>`;
                return;
            }
            const statusNames = { new: "Новая", in_progress: "В работе", completed: "Выполнена", cancelled: "Отменена" };
            ordersContainer.innerHTML = orders.map((order) => `
                <article class="order-card">
                    <div class="order-card-head"><div><span>Заявка №${order.id}</span><h2>${escapeHtml(statusNames[order.status] || order.status)}</h2></div><strong>${formatPrice(order.total_price)}</strong></div>
                    <p><b>Адрес:</b> ${escapeHtml(order.address)}</p>
                    ${order.comment ? `<p><b>Комментарий:</b> ${escapeHtml(order.comment)}</p>` : ""}
                    <div class="order-card-items">${order.items.map((item) => `<div class="order-review-item"><span>${escapeHtml(item.service_title || "Услуга")} × ${item.quantity}</span>
                        ${order.status === "completed" && !reviewed.has(`${order.id}:${item.service_id}`) ? `
                            <form class="order-review-form" data-order-id="${order.id}" data-service-id="${item.service_id}">
                                <label>Оценка<select name="rating" required><option value="5">5 — отлично</option><option value="4">4 — хорошо</option><option value="3">3 — нормально</option><option value="2">2 — плохо</option><option value="1">1 — очень плохо</option></select></label>
                                <input name="comment" type="text" maxlength="2000" placeholder="Комментарий (необязательно)">
                                <button class="btn btn-light" type="submit">Оставить отзыв</button>
                            </form>` : ""}
                        ${reviewed.has(`${order.id}:${item.service_id}`) ? `<small class="review-submitted">✓ Отзыв отправлен</small>` : ""}
                    </div>`).join("")}</div>
                </article>
            `).join("");
            ordersContainer.querySelectorAll(".order-review-form").forEach((form) => {
                form.addEventListener("submit", async (event) => {
                    event.preventDefault();
                    const submit = form.querySelector('button[type="submit"]');
                    submit.disabled = true;
                    const formData = new FormData(form);
                    try {
                        const response = await fetch("/reviews/", {
                            method: "POST",
                            headers: { ...authHeaders, "Content-Type": "application/json" },
                            body: JSON.stringify({
                                order_id: Number(form.dataset.orderId),
                                service_id: Number(form.dataset.serviceId),
                                rating: Number(formData.get("rating")),
                                comment: formData.get("comment") || ""
                            })
                        });
                        const data = await response.json();
                        if (!response.ok) throw new Error(data.detail || "Не удалось отправить отзыв");
                        showToast("Спасибо за ваш отзыв!");
                        loadOrders();
                    } catch (error) {
                        showToast(error.message, true);
                        submit.disabled = false;
                    }
                });
            });
        } catch (error) {
            ordersContainer.innerHTML = `<div class="empty-account"><h2>Ошибка</h2><p>${error.message}</p></div>`;
        }
    }
    loadOrders();
}

async function readApiResponse(response, fallbackMessage) {
    let data = {};
    if (response.status !== 204) {
        data = await response.json();
    }
    if (!response.ok) throw new Error(data.detail || fallbackMessage);
    return data;
}

const supportPage = document.querySelector("#support-page");
if (supportPage) {
    const ticketList = document.querySelector("#support-ticket-list");
    const conversation = document.querySelector("#support-conversation");
    const createForm = document.querySelector("#support-create-form");
    const createMessage = document.querySelector("#support-create-message");
    const statusNames = { open: "Открыто", in_progress: "В работе", closed: "Закрыто" };

    async function showTicket(ticketId) {
        try {
            const response = await fetch(`/support/tickets/${ticketId}`, { headers: authHeaders });
            const ticket = await readApiResponse(response, "Не удалось открыть обращение");
            conversation.innerHTML = `
                <div class="conversation-heading"><div><span class="auth-kicker">Обращение №${ticket.id}</span><h2>${escapeHtml(ticket.subject)}</h2></div>
                    <span class="ticket-status ${escapeHtml(ticket.status)}">${escapeHtml(statusNames[ticket.status] || ticket.status)}</span></div>
                <div class="conversation-messages">${ticket.messages.map((message) => `
                    <article class="conversation-message ${message.is_staff ? "staff" : ""}">
                        <div><strong>${escapeHtml(message.sender_name)}</strong><small>${escapeHtml(new Date(message.created_at).toLocaleString("ru-RU"))}</small></div>
                        <p>${escapeHtml(message.body).replace(/\n/g, "<br>")}</p>
                    </article>`).join("")}
                </div>
                ${ticket.status === "closed" ? `<p class="closed-notice">Обращение закрыто. Чтобы продолжить, создайте новое.</p>` : `
                    <form id="support-reply-form" class="support-reply-form">
                        <label>Ваш ответ<textarea name="body" rows="3" required minlength="2" maxlength="4000"></textarea></label>
                        <button class="btn" type="submit">Отправить ответ</button>
                    </form>`}`;
            const replyForm = document.querySelector("#support-reply-form");
            replyForm?.addEventListener("submit", async (event) => {
                event.preventDefault();
                const submit = replyForm.querySelector("button");
                submit.disabled = true;
                try {
                    const formData = new FormData(replyForm);
                    const response = await fetch(`/support/tickets/${ticket.id}/messages`, {
                        method: "POST",
                        headers: { ...authHeaders, "Content-Type": "application/json" },
                        body: JSON.stringify({ body: formData.get("body") })
                    });
                    await readApiResponse(response, "Не удалось отправить ответ");
                    await showTicket(ticket.id);
                    await loadTickets(ticket.id);
                } catch (error) {
                    showToast(error.message, true);
                    submit.disabled = false;
                }
            });
        } catch (error) {
            conversation.innerHTML = `<div class="empty"><p>${escapeHtml(error.message)}</p></div>`;
        }
    }

    async function loadTickets(activeId) {
        try {
            const response = await fetch("/support/tickets/", { headers: authHeaders });
            const tickets = await readApiResponse(response, "Не удалось загрузить обращения");
            ticketList.innerHTML = tickets.length ? tickets.map((ticket) => `
                <button class="support-ticket-link ${ticket.id === activeId ? "active" : ""}" type="button" data-id="${ticket.id}">
                    <strong>${escapeHtml(ticket.subject)}</strong><span>№${ticket.id} · ${escapeHtml(statusNames[ticket.status] || ticket.status)}</span>
                    <small>${escapeHtml(new Date(ticket.updated_at).toLocaleDateString("ru-RU"))}</small>
                </button>`).join("")
                : `<div class="empty"><p>У вас пока нет обращений.</p></div>`;
            ticketList.querySelectorAll(".support-ticket-link").forEach((button) => {
                button.addEventListener("click", () => showTicket(button.dataset.id));
            });
            if (activeId) ticketList.querySelector(`[data-id="${activeId}"]`)?.classList.add("active");
        } catch (error) {
            ticketList.innerHTML = `<div class="empty"><p>${escapeHtml(error.message)}</p></div>`;
        }
    }

    if (!token) {
        setMessage(createMessage, "Войдите в аккаунт, чтобы создать обращение.");
        createForm.querySelectorAll("input, textarea, button").forEach((field) => field.disabled = true);
        ticketList.innerHTML = `<div class="empty"><a href="/login">Войти в аккаунт</a></div>`;
    } else {
        createForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            const submit = createForm.querySelector("button");
            submit.disabled = true;
            try {
                const formData = new FormData(createForm);
                const response = await fetch("/support/tickets/", {
                    method: "POST",
                    headers: { ...authHeaders, "Content-Type": "application/json" },
                    body: JSON.stringify({
                        subject: formData.get("subject"),
                        message: formData.get("message")
                    })
                });
                const ticket = await readApiResponse(response, "Не удалось создать обращение");
                createForm.reset();
                setMessage(createMessage, "Обращение создано.", true);
                await loadTickets(ticket.id);
                await showTicket(ticket.id);
            } catch (error) {
                setMessage(createMessage, error.message);
            } finally {
                submit.disabled = false;
            }
        });
        loadTickets();
    }
}

const adminPage = document.querySelector("#admin-page");
if (adminPage) {
    const accessMessage = document.querySelector("#admin-access-message");
    const dashboard = document.querySelector("#admin-dashboard");

    async function loadAdminCertificates() {
        const container = document.querySelector("#admin-certificates");
        const response = await fetch("/profile/admin/certificates?status=pending", { headers: authHeaders });
        const certificates = await readApiResponse(response, "Не удалось загрузить документы");
        container.innerHTML = certificates.length ? certificates.map((certificate) => `
            <article class="admin-item">
                <div class="admin-item-main"><div><span class="auth-kicker">${escapeHtml(certificate.specialist_name)} · ${escapeHtml(certificate.specialist_email)}</span>
                    <h3>${escapeHtml(certificate.title)}</h3><p>${escapeHtml(certificate.issuer || "Организация не указана")}</p></div>
                    <button class="btn btn-light certificate-download" type="button" data-url="${escapeHtml(certificate.file_url)}">Проверить документ</button></div>
                <div class="admin-actions"><button class="btn certificate-approve" type="button" data-id="${certificate.id}">Подтвердить</button>
                    <button class="btn btn-light certificate-reject" type="button" data-id="${certificate.id}">Отклонить</button></div>
            </article>`).join("")
            : `<div class="empty"><p>Документов на проверке нет.</p></div>`;
        container.querySelectorAll(".certificate-approve, .certificate-reject").forEach((button) => {
            button.addEventListener("click", async () => {
                const approved = button.classList.contains("certificate-approve");
                const reason = approved ? null : window.prompt("Укажите причину отклонения:");
                if (!approved && !reason) return;
                button.disabled = true;
                try {
                    const response = await fetch(`/profile/admin/certificates/${button.dataset.id}`, {
                        method: "PATCH",
                        headers: { ...authHeaders, "Content-Type": "application/json" },
                        body: JSON.stringify({
                            status: approved ? "approved" : "rejected",
                            rejection_reason: reason
                        })
                    });
                    await readApiResponse(response, "Не удалось обновить сертификат");
                    showToast(approved ? "Сертификат подтверждён" : "Сертификат отклонён");
                    await loadAdminCertificates();
                } catch (error) {
                    showToast(error.message, true);
                    button.disabled = false;
                }
            });
        });
        container.querySelectorAll(".certificate-download").forEach((button) => {
            button.addEventListener("click", async () => {
                try {
                    await downloadPrivateFile(button.dataset.url);
                } catch (error) {
                    showToast(error.message, true);
                }
            });
        });
    }

    async function loadAdminTickets() {
        const container = document.querySelector("#admin-tickets");
        const response = await fetch("/support/tickets/", { headers: authHeaders });
        const tickets = await readApiResponse(response, "Не удалось загрузить обращения поддержки");
        const statuses = { open: "Открыто", in_progress: "В работе", closed: "Закрыто" };
        container.innerHTML = tickets.length ? tickets.map((ticket) => `
            <article class="admin-item admin-ticket" data-id="${ticket.id}">
                <div class="admin-item-main"><div><span class="auth-kicker">${escapeHtml(ticket.user_name)} · ${escapeHtml(ticket.user_email)}</span>
                    <h3>№${ticket.id} · ${escapeHtml(ticket.subject)}</h3><small>${escapeHtml(statuses[ticket.status] || ticket.status)}</small></div>
                    <select class="admin-ticket-status" aria-label="Статус обращения">
                        ${Object.entries(statuses).map(([value, name]) => `<option value="${value}" ${ticket.status === value ? "selected" : ""}>${name}</option>`).join("")}
                    </select></div>
                <div class="conversation-messages">${ticket.messages.map((message) => `
                    <article class="conversation-message ${message.is_staff ? "staff" : ""}"><div><strong>${escapeHtml(message.sender_name)}</strong>
                        <small>${escapeHtml(new Date(message.created_at).toLocaleString("ru-RU"))}</small></div>
                        <p>${escapeHtml(message.body).replace(/\n/g, "<br>")}</p></article>`).join("")}</div>
                <form class="admin-ticket-reply support-reply-form"><label>Ответ<textarea name="body" rows="2" required minlength="2" maxlength="4000"></textarea></label>
                    <button class="btn btn-light" type="submit">Ответить</button></form>
            </article>`).join("")
            : `<div class="empty"><p>Обращений пока нет.</p></div>`;
        container.querySelectorAll(".admin-ticket").forEach((card) => {
            const ticketId = card.dataset.id;
            card.querySelector(".admin-ticket-status").addEventListener("change", async (event) => {
                try {
                    const response = await fetch(`/support/tickets/${ticketId}/status`, {
                        method: "PATCH",
                        headers: { ...authHeaders, "Content-Type": "application/json" },
                        body: JSON.stringify({ status: event.target.value })
                    });
                    await readApiResponse(response, "Не удалось изменить статус");
                    showToast("Статус обращения обновлён");
                } catch (error) {
                    showToast(error.message, true);
                    await loadAdminTickets();
                }
            });
            card.querySelector(".admin-ticket-reply").addEventListener("submit", async (event) => {
                event.preventDefault();
                const form = event.currentTarget;
                const submit = form.querySelector("button");
                submit.disabled = true;
                try {
                    const formData = new FormData(form);
                    const response = await fetch(`/support/tickets/${ticketId}/messages`, {
                        method: "POST",
                        headers: { ...authHeaders, "Content-Type": "application/json" },
                        body: JSON.stringify({ body: formData.get("body") })
                    });
                    await readApiResponse(response, "Не удалось отправить ответ");
                    await loadAdminTickets();
                } catch (error) {
                    showToast(error.message, true);
                    submit.disabled = false;
                }
            });
        });
    }

    async function loadAdminOrders() {
        const container = document.querySelector("#admin-orders");
        const response = await fetch("/orders/admin/all", { headers: authHeaders });
        const orders = await readApiResponse(response, "Не удалось загрузить заявки");
        const statuses = { new: "Новая", in_progress: "В работе", completed: "Выполнена", cancelled: "Отменена" };
        container.innerHTML = orders.length ? orders.map((order) => `
            <article class="admin-order" data-id="${order.id}">
                <div><strong>Заявка №${order.id}</strong><span>${escapeHtml(order.address)} · ${formatPrice(order.total_price)}</span></div>
                <select class="admin-order-status" aria-label="Статус заявки">
                    ${Object.entries(statuses).map(([value, name]) => `<option value="${value}" ${order.status === value ? "selected" : ""}>${name}</option>`).join("")}
                </select>
            </article>`).join("")
            : `<div class="empty"><p>Заявок пока нет.</p></div>`;
        container.querySelectorAll(".admin-order").forEach((card) => {
            card.querySelector("select").addEventListener("change", async (event) => {
                try {
                    const response = await fetch(`/orders/${card.dataset.id}/status`, {
                        method: "PATCH",
                        headers: { ...authHeaders, "Content-Type": "application/json" },
                        body: JSON.stringify({ status: event.target.value })
                    });
                    await readApiResponse(response, "Не удалось изменить статус заявки");
                    showToast("Статус заявки обновлён");
                } catch (error) {
                    showToast(error.message, true);
                    await loadAdminOrders();
                }
            });
        });
    }

    async function loadAdminPage() {
        if (!token) {
            setMessage(accessMessage, "Войдите под аккаунтом администратора.");
            return;
        }
        try {
            const response = await fetch("/auth/me", { headers: authHeaders });
            const currentUser = await readApiResponse(response, "Не удалось проверить аккаунт");
            if (currentUser.role !== "admin") {
                setMessage(accessMessage, "Доступ к панели есть только у администратора.");
                return;
            }
            accessMessage.hidden = true;
            dashboard.hidden = false;
            await Promise.all([loadAdminCertificates(), loadAdminTickets(), loadAdminOrders()]);
        } catch (error) {
            setMessage(accessMessage, error.message);
        }
    }
    loadAdminPage();
}
