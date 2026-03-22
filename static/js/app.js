document.addEventListener("DOMContentLoaded", function () {
    setupNavigation();
    setupDismissables();
    setupFlashMessages();
    setupImageLoading();
    setupGlobalLightbox();
    setupAutoGrowInputs();
    setupChatExperience();
    setupMarketplaceApp();
    setupPremiumMotion();
});

function setupNavigation() {
    var navToggle = document.querySelector("[data-toggle-target]");
    if (navToggle) {
        navToggle.addEventListener("click", function () {
            var target = document.querySelector(navToggle.getAttribute("data-toggle-target"));
            if (!target) {
                return;
            }
            var willOpen = !target.classList.contains("open");
            target.classList.toggle("open", willOpen);
            navToggle.setAttribute("aria-expanded", willOpen ? "true" : "false");
        });
    }

    var dropdownTriggers = document.querySelectorAll("[data-dropdown-target]");
    dropdownTriggers.forEach(function (trigger) {
        trigger.addEventListener("click", function (event) {
            event.preventDefault();
            event.stopPropagation();
            var target = document.querySelector(trigger.getAttribute("data-dropdown-target"));
            if (!target) {
                return;
            }
            var isOpen = target.classList.contains("open");
            document.querySelectorAll(".dropdown-menu.open").forEach(function (menu) {
                if (menu !== target) {
                    menu.classList.remove("open");
                }
            });
            target.classList.toggle("open", !isOpen);
            trigger.setAttribute("aria-expanded", isOpen ? "false" : "true");
        });
    });

    document.addEventListener("click", function (event) {
        if (!event.target.closest(".dropdown")) {
            document.querySelectorAll(".dropdown-menu.open").forEach(function (menu) {
                menu.classList.remove("open");
            });
            document.querySelectorAll("[data-dropdown-target]").forEach(function (trigger) {
                trigger.setAttribute("aria-expanded", "false");
            });
        }

        if (!event.target.closest(".site-nav")) {
            var menu = document.querySelector(".site-nav__menu.open");
            var toggle = document.querySelector(".site-nav__toggle");
            if (menu && toggle && window.innerWidth <= 1024) {
                menu.classList.remove("open");
                toggle.setAttribute("aria-expanded", "false");
            }
        }
    });

    window.addEventListener("resize", function () {
        if (window.innerWidth > 1024) {
            var menu = document.querySelector(".site-nav__menu");
            var toggle = document.querySelector(".site-nav__toggle");
            if (menu) {
                menu.classList.remove("open");
            }
            if (toggle) {
                toggle.setAttribute("aria-expanded", "false");
            }
        }
    });

    var mobileSearchButtons = document.querySelectorAll("[data-mobile-search]");
    mobileSearchButtons.forEach(function (button) {
        button.addEventListener("click", function () {
            var homeUrl = document.querySelector(".site-brand");
            var searchInput = document.querySelector(".site-search__input");

            if (searchInput) {
                searchInput.focus();
                searchInput.scrollIntoView({ behavior: "smooth", block: "center" });
                return;
            }

            if (homeUrl) {
                window.location.href = homeUrl.getAttribute("href");
            }
        });
    });
}

function setupDismissables() {
    document.querySelectorAll("[data-bs-toggle='collapse']").forEach(function (trigger) {
        trigger.addEventListener("click", function () {
            var selector = trigger.getAttribute("data-bs-target");
            var target = selector ? document.querySelector(selector) : null;
            if (!target) {
                return;
            }
            var shouldOpen = !target.classList.contains("open");
            target.classList.toggle("open", shouldOpen);
            trigger.setAttribute("aria-expanded", shouldOpen ? "true" : "false");
            target.style.display = shouldOpen ? "block" : "none";
        });
    });

    document.querySelectorAll("[data-bs-dismiss='alert']").forEach(function (trigger) {
        trigger.addEventListener("click", function () {
            var alert = trigger.closest(".alert");
            if (alert) {
                alert.style.display = "none";
            }
        });
    });
}

function setupFlashMessages() {
    var stack = document.querySelector(".flash-stack");
    var messages = document.querySelectorAll("[data-flash-message]");
    if (!stack || !messages.length) {
        return;
    }

    function removeMessage(message) {
        if (!message || message.classList.contains("is-leaving")) {
            return;
        }

        message.classList.add("is-leaving");
        window.setTimeout(function () {
            if (message.parentNode) {
                message.parentNode.removeChild(message);
            }

            if (!stack.querySelector("[data-flash-message]")) {
                stack.remove();
            }
        }, 280);
    }

    messages.forEach(function (message, index) {
        var closeButton = message.querySelector("[data-flash-close]");
        if (closeButton) {
            closeButton.addEventListener("click", function () {
                removeMessage(message);
            });
        }

        window.setTimeout(function () {
            removeMessage(message);
        }, 3000 + index * 180);
    });
}

function setupImageLoading() {
    document.querySelectorAll("img").forEach(function (image) {
        if (image.complete) {
            image.classList.add("is-loaded");
            return;
        }
        image.addEventListener("load", function () {
            image.classList.add("is-loaded");
            var shell = image.closest("[data-image-shell]");
            if (shell) {
                shell.classList.add("is-loaded");
            }
        });
    });
}

function setupGlobalLightbox() {
    var galleryItems = Array.from(document.querySelectorAll("[data-lightbox-item]"));
    var triggers = Array.from(document.querySelectorAll("[data-lightbox-open]"));
    if (!galleryItems.length || !triggers.length) {
        return;
    }

    var viewer = document.createElement("div");
    viewer.className = "app-lightbox";
    viewer.setAttribute("aria-hidden", "true");
    viewer.innerHTML = [
        '<div class="app-lightbox__dialog">',
        '<button type="button" class="app-lightbox__close" data-lightbox-close aria-label="Close viewer">×</button>',
        '<button type="button" class="app-lightbox__nav app-lightbox__nav--prev" data-lightbox-prev aria-label="Previous image">‹</button>',
        '<div class="app-lightbox__stage">',
        '<div class="app-lightbox__loader"></div>',
        '<img class="app-lightbox__image" alt="">',
        "</div>",
        '<button type="button" class="app-lightbox__nav app-lightbox__nav--next" data-lightbox-next aria-label="Next image">›</button>',
        "</div>"
    ].join("");
    document.body.appendChild(viewer);

    var stageImage = viewer.querySelector(".app-lightbox__image");
    var stageLoader = viewer.querySelector(".app-lightbox__loader");
    var closeButton = viewer.querySelector("[data-lightbox-close]");
    var prevButton = viewer.querySelector("[data-lightbox-prev]");
    var nextButton = viewer.querySelector("[data-lightbox-next]");
    var activeGallery = [];
    var activeIndex = 0;

    function paintImage(index) {
        if (!activeGallery.length) {
            return;
        }
        activeIndex = (index + activeGallery.length) % activeGallery.length;
        var item = activeGallery[activeIndex];
        stageLoader.style.display = "block";
        stageImage.classList.remove("is-loaded");
        stageImage.src = item.src;
        stageImage.alt = item.alt || "";
    }

    function openViewer(galleryName, clickedIndex) {
        activeGallery = galleryItems
            .filter(function (item) {
                return item.getAttribute("data-lightbox-gallery") === galleryName;
            })
            .map(function (item) {
                return {
                    src: item.getAttribute("data-lightbox-src") || item.getAttribute("src"),
                    alt: item.getAttribute("data-lightbox-alt") || item.getAttribute("alt") || ""
                };
            });

        if (!activeGallery.length) {
            return;
        }

        viewer.classList.add("is-open");
        viewer.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
        paintImage(clickedIndex);
    }

    function closeViewer() {
        viewer.classList.remove("is-open");
        viewer.setAttribute("aria-hidden", "true");
        document.body.style.overflow = "";
    }

    triggers.forEach(function (trigger, index) {
        trigger.addEventListener("click", function () {
            var triggerIndex = Number(trigger.getAttribute("data-lightbox-index"));
            openViewer(
                trigger.getAttribute("data-lightbox-gallery"),
                Number.isNaN(triggerIndex) ? getGalleryIndex(trigger, index) : triggerIndex
            );
        });
    });

    stageImage.addEventListener("load", function () {
        stageLoader.style.display = "none";
        stageImage.classList.add("is-loaded");
    });

    prevButton.addEventListener("click", function () {
        paintImage(activeIndex - 1);
    });

    nextButton.addEventListener("click", function () {
        paintImage(activeIndex + 1);
    });

    closeButton.addEventListener("click", closeViewer);

    viewer.addEventListener("click", function (event) {
        if (event.target === viewer) {
            closeViewer();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (!viewer.classList.contains("is-open")) {
            return;
        }
        if (event.key === "Escape") {
            closeViewer();
        }
        if (event.key === "ArrowLeft") {
            paintImage(activeIndex - 1);
        }
        if (event.key === "ArrowRight") {
            paintImage(activeIndex + 1);
        }
    });
}

function getGalleryIndex(trigger, fallbackIndex) {
    var galleryName = trigger.getAttribute("data-lightbox-gallery");
    var group = Array.from(document.querySelectorAll('[data-lightbox-item][data-lightbox-gallery="' + galleryName + '"]'));
    var index = group.indexOf(trigger);
    return index === -1 ? fallbackIndex : index;
}

function setupAutoGrowInputs() {
    document.querySelectorAll("textarea[data-autogrow]").forEach(function (field) {
        function resize() {
            field.style.height = "auto";
            field.style.height = Math.min(field.scrollHeight, 140) + "px";
        }
        resize();
        field.addEventListener("input", resize);
    });
}

function setupChatExperience() {
    var history = document.querySelector("[data-chat-history]");
    if (history) {
        history.scrollTop = history.scrollHeight;
    }

    var input = document.querySelector("[data-chat-input]");
    var status = document.querySelector("[data-chat-status]");
    if (input && status) {
        input.addEventListener("input", function () {
            status.textContent = input.value.trim() ? "Drafting message..." : "Press Enter or tap send";
        });
        input.addEventListener("keydown", function (event) {
            if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                var form = input.closest("form");
                if (form) {
                    form.requestSubmit();
                }
            }
        });
    }
}

function setupMarketplaceApp() {
    var root = document.querySelector("[data-marketplace-app]");
    if (!root) {
        return;
    }
    setupCarousel(root, { currentSlide: 0 });
    setupLaneControls(root);
}

function setupCarousel(root, state) {
    var slides = Array.from(root.querySelectorAll("[data-slide]"));
    var dotsHost = root.querySelector("[data-carousel-dots]");
    var prevButton = root.querySelector("[data-carousel-prev]");
    var nextButton = root.querySelector("[data-carousel-next]");

    if (!slides.length || !dotsHost || !prevButton || !nextButton) {
        return;
    }

    dotsHost.innerHTML = slides.map(function (_, index) {
        return '<button class="hero-carousel__dot' + (index === 0 ? " is-active" : "") + '" type="button" data-carousel-dot="' + index + '" aria-label="Go to slide ' + (index + 1) + '"></button>';
    }).join("");

    var dots = Array.from(dotsHost.querySelectorAll("[data-carousel-dot]"));

    function paintSlides() {
        slides.forEach(function (slide, index) {
            slide.classList.toggle("is-active", index === state.currentSlide);
        });
        dots.forEach(function (dot, index) {
            dot.classList.toggle("is-active", index === state.currentSlide);
        });
    }

    function goToSlide(nextIndex) {
        state.currentSlide = (nextIndex + slides.length) % slides.length;
        paintSlides();
    }

    prevButton.addEventListener("click", function () {
        goToSlide(state.currentSlide - 1);
    });

    nextButton.addEventListener("click", function () {
        goToSlide(state.currentSlide + 1);
    });

    dots.forEach(function (dot) {
        dot.addEventListener("click", function () {
            goToSlide(Number(dot.getAttribute("data-carousel-dot")));
        });
    });

    window.setInterval(function () {
        goToSlide(state.currentSlide + 1);
    }, 5000);
}

function setupLaneControls(root) {
    root.querySelectorAll(".product-lane__wrap").forEach(function (lane) {
        var scroller = lane.querySelector(".product-scroller");
        var left = lane.querySelector("[data-scroll-left]");
        var right = lane.querySelector("[data-scroll-right]");
        if (!scroller || !left || !right) {
            return;
        }

        left.addEventListener("click", function () {
            scroller.scrollBy({ left: -340, behavior: "smooth" });
        });
        right.addEventListener("click", function () {
            scroller.scrollBy({ left: 340, behavior: "smooth" });
        });
    });
}

function setupPremiumMotion() {
    document.querySelectorAll(".icon-link, .mobile-bottom-nav__item, .sidebar-toggle-btn").forEach(function (item) {
        item.classList.add("nav-icon");
    });

    document.querySelectorAll(".surface-panel, .account-panel, .account-header, .hero-carousel, .product-lane, .market-status-card, .category-rail, .notifications-list, .cart-items, .order-items").forEach(function (item) {
        item.classList.add("section");
    });

    var fadeTargets = document.querySelectorAll(
        ".card, .order-card, .product-card, .surface-panel, .account-panel, .account-header, .hero-slide__content, .hero-slide h1, .hero-slide p, .market-status-card, .category-rail, .product-lane, .notification-card, .offer-card, .cart-item"
    );
    fadeTargets.forEach(function (item) {
        item.classList.add("fade-in");
    });

    document.querySelectorAll(".product-scroller, .elite-grid, .wishlist-grid, .seller-spotlight-grid, .notifications-list, .cart-items, .order-items").forEach(function (grid) {
        Array.from(grid.children).forEach(function (child, index) {
            child.classList.add("fade-in");
            child.style.animationDelay = Math.min(index * 0.1, 0.5) + "s";
        });
    });

    document.querySelectorAll(".btn-primary").forEach(function (btn) {
        if (btn.dataset.rippleBound === "true") {
            return;
        }
        btn.dataset.rippleBound = "true";
        btn.addEventListener("click", function (e) {
            var ripple = document.createElement("span");
            ripple.className = "ripple";

            var rect = btn.getBoundingClientRect();
            var size = Math.max(rect.width, rect.height);
            ripple.style.width = size + "px";
            ripple.style.height = size + "px";
            ripple.style.left = e.clientX - rect.left - size / 2 + "px";
            ripple.style.top = e.clientY - rect.top - size / 2 + "px";

            btn.appendChild(ripple);

            window.setTimeout(function () {
                ripple.remove();
            }, 600);
        });
    });

    document.querySelectorAll(".btn-primary").forEach(function (btn) {
        var label = (btn.textContent || "").trim();
        if (!/buy|add to cart/i.test(label) || btn.dataset.addedBound === "true") {
            return;
        }
        btn.dataset.addedBound = "true";
        btn.addEventListener("click", function () {
            var originalLabel = btn.dataset.originalLabel || label;
            btn.dataset.originalLabel = originalLabel;
            btn.textContent = "✔ Added";
            window.setTimeout(function () {
                btn.textContent = originalLabel;
            }, 1000);
        });
    });

    var sections = document.querySelectorAll(".section");
    function revealSections() {
        sections.forEach(function (sec) {
            var rect = sec.getBoundingClientRect();
            if (rect.top < window.innerHeight - 100) {
                sec.classList.add("visible");
            }
        });
    }

    window.addEventListener("scroll", revealSections, { passive: true });
    revealSections();
}

function escapeHtml(value) {
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}
