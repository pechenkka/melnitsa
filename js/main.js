if(window.NodeList&&!NodeList.prototype.forEach){NodeList.prototype.forEach=function(c,t){Array.prototype.forEach.call(this,c,t);};}if(window.Element&&!Element.prototype.matches){Element.prototype.matches=Element.prototype.msMatchesSelector||Element.prototype.webkitMatchesSelector;}if(window.Element&&!Element.prototype.closest){Element.prototype.closest=function(s){var e=this;while(e&&e.nodeType===1){if(e.matches(s))return e;e=e.parentElement||e.parentNode;}return null;};}
(function (factory) {
    var jq = (typeof window !== 'undefined' && window.jQuery) ? window.jQuery : null;
    factory(jq);
})(function ($) {
    "use strict";

    var themeStorageKey = 'alpha-theme';
    var root = document.documentElement;
    var leadSiteKey = 'melnitsa';

    function supportsDvh() {
        try {
            return !!(window.CSS && CSS.supports && CSS.supports('height', '1dvh'));
        } catch (e) {
            return false;
        }
    }

    function setAlphaVhVar() {
        try {
            var vh = (window.innerHeight * 0.01) + 'px';
            root.style.setProperty('--alpha-vh', vh);
        } catch (e) {}
    }

    if (!supportsDvh()) {
        setAlphaVhVar();
        window.addEventListener('resize', setAlphaVhVar);
        window.addEventListener('orientationchange', setAlphaVhVar);
    }

    var supportsPassive = false;
    try {
        var passiveOpts = Object.defineProperty({}, 'passive', {
            get: function () { supportsPassive = true; }
        });
        var noop = function () {};
        window.addEventListener('testPassive', noop, passiveOpts);
        window.removeEventListener('testPassive', noop, passiveOpts);
    } catch (e) {
        supportsPassive = false;
    }

    function safeGetStorage(key) {
        try {
            return localStorage.getItem(key);
        } catch (e) {
            return null;
        }
    }

    function safeSetStorage(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch (e) {}
    }

    function getPreferredTheme() {
try {
            if (typeof document !== 'undefined' && document.cookie) {
                var match = document.cookie.match(/(?:^|; )alpha-theme=(light|dark)(?:;|$)/);
                if (match && (match[1] === 'light' || match[1] === 'dark')) {
                    return match[1];
                }
            }
        } catch (e) {

        }
        var stored = safeGetStorage(themeStorageKey);
        if (stored === 'light' || stored === 'dark') return stored;
return 'light';
    }

    function setTheme(theme) {
        var value = theme === 'dark' ? 'dark' : 'light';

        root.setAttribute('data-theme', value);
        root.setAttribute('data-bs-theme', value);

        safeSetStorage(themeStorageKey, value);
try {
            if (typeof document !== 'undefined') {

                document.cookie = 'alpha-theme=' + value + '; path=/; max-age=' + (60 * 60 * 24 * 365 * 10);
            }
        } catch (e) {

        }
    }

    function nowMs() {
        if (window.performance && typeof window.performance.now === 'function') {
            return window.performance.now();
        }
        return Date.now();
    }

    var reduceMotion = false;
    if (window.matchMedia) {
        reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }

    var currentTheme = getPreferredTheme();
    setTheme(currentTheme);

    function markLoaded() {
        try {
            if (document.body){document.body.classList.add('is-loaded');}
        } catch (e) {}
    }

    var spinnerEl = document.getElementById('spinner');

    var spinnerShownAt = null;
    var spinnerHidden = false;

    var spinnerMinMs = reduceMotion ? 0 : 80;

    var spinnerMaxMs = 5000;

    function isSpinnerRequested() {
        try {
            return document.documentElement.classList.contains('alpha-preloading')||document.documentElement.classList.contains('alpha-transitioning');
        } catch (e) {
            return false;
        }
    }

    function showSpinner() {
        if (!spinnerEl) return;
        if (spinnerHidden) spinnerHidden = false;
        try { document.documentElement.classList.add('alpha-transitioning'); } catch (e) {}

        if (!spinnerEl.classList.contains('show')) {
            spinnerEl.classList.add('show');
        }
        spinnerEl.setAttribute('aria-busy', 'true');

        if (spinnerShownAt === null) spinnerShownAt = nowMs();

        
        try {
            if (window.__spinnerSafety) clearTimeout(window.__spinnerSafety);
            window.__spinnerSafety = setTimeout(function () {
                hideSpinner(true);
            }, 3000);
        } catch (e) {}
    }

    function hideSpinner(immediate) {
        if (!spinnerEl) {
            initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
            return;
        }

        if (spinnerHidden) {
            initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
            return;
        }

        try { document.documentElement.classList.remove('alpha-preloading');
            document.documentElement.classList.remove('alpha-transitioning'); } catch (e) {}

        if (immediate || reduceMotion) {

            try {
                spinnerEl.style.transition = 'none';
                spinnerEl.classList.remove('show');

                spinnerEl.offsetHeight;
                spinnerEl.style.transition = '';
            } catch (e) {
                spinnerEl.classList.remove('show');
            }
            spinnerEl.setAttribute('aria-busy', 'false');
            spinnerHidden = true;
            initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
            return;
        }

        spinnerEl.classList.remove('show');
        spinnerEl.setAttribute('aria-busy', 'false');
        spinnerHidden = true;
        initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
    }

    function scheduleSpinnerHide(immediate) {
        if (!spinnerEl) {
            initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
            return;
        }

        var active = spinnerEl.classList.contains('show') || isSpinnerRequested();
        if (!active) {
            hideSpinner(true);
            return;
        }

        if (spinnerShownAt === null) spinnerShownAt = nowMs();
        var elapsed = nowMs() - spinnerShownAt;
        var wait = Math.max(0, spinnerMinMs - elapsed);

        if (immediate) {
            hideSpinner(true);
            return;
        }

        setTimeout(function () {

            try {
                requestAnimationFrame(function () {
                    requestAnimationFrame(function () {
                        hideSpinner(false);
                    });
                });
            } catch (e) {
                hideSpinner(false);
            }
        }, wait);
    }

    if (spinnerEl) {

        if (isSpinnerRequested()) {
            showSpinner();
        } else {

            hideSpinner(true);
        }

        if (document.readyState === 'interactive' || document.readyState === 'complete') {
            scheduleSpinnerHide(false);
        } else {
            document.addEventListener('DOMContentLoaded', function () {
                scheduleSpinnerHide(false);
            }, { once: true });
        }

        window.addEventListener('load', function () {
            scheduleSpinnerHide(false);
        }, { once: true });

        window.addEventListener('pageshow', function (e) {
            try{if(window.__spinnerCooldown){clearTimeout(window.__spinnerCooldown);window.__spinnerCooldown=null;}}catch(err){}
            try{if(window.__spinnerSafety){clearTimeout(window.__spinnerSafety);window.__spinnerSafety=null;}}catch(err){}
            try{if(document.body){document.body.classList.add('is-loaded');}}catch(err){}
            
            try { hideSpinner(true); } catch (err) {}
        });

        
        document.addEventListener('visibilitychange', function () {
            try {
                if (document.visibilityState === 'visible' && spinnerEl && spinnerEl.classList.contains('show')) {
                    hideSpinner(true);
                }
            } catch (e) {}
        });

        setTimeout(function () {
            hideSpinner(true);
        }, spinnerMaxMs);

        document.addEventListener('dragstart',function(ev){try{var t=ev&&ev.target;if(t&&t.tagName==='IMG'&&(t.classList.contains('logo')||t.classList.contains('preload-logo'))){ev.preventDefault();}}catch(e){}});
document.addEventListener('click', function (ev) {
            try {
                if (!ev || ev.defaultPrevented) return;
                if (typeof ev.button === 'number' && ev.button !== 0) return;
                if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;

                var a = ev.target && ev.target.closest ? ev.target.closest('a') : null;
                if (!a) return;

                if (a.hasAttribute('download')) return;

                var target = (a.getAttribute('target') || '').toLowerCase();
                if (target && target !== '_self') return;

                var hrefAttr = a.getAttribute('href');
                if (!hrefAttr) return;

                if (hrefAttr.charAt(0) === '#') return;
                if (/^(mailto:|tel:|javascript:)/i.test(hrefAttr)) return;

                var url;
                try { url = new URL(a.href, window.location.href); } catch (e) { return; }
                if (url.origin !== window.location.origin) return;

                if (url.pathname === window.location.pathname && url.search === window.location.search && url.hash) return;

                if (!/\.html?(\?.*)?(#.*)?$/i.test(url.pathname + url.search + url.hash)) return;

                ev.preventDefault();
                try{sessionStorage.setItem('alpha-transition','1')}catch(e){}
                try{showSpinner()}catch(e){}                try {
                    requestAnimationFrame(function () {
                        window.location.assign(url.href);
                    });
                } catch (e) {
                    window.location.assign(url.href);
                }
            } catch (e) {}
        }, true);

        window.addEventListener('beforeunload', function () {
            try{showSpinner()}catch(e){}
        });
    } else {
        initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();
    }

if (!reduceMotion && typeof WOW !== 'undefined') {
        try {
            new WOW().init();
        } catch (e) {}
    }

    if (!reduceMotion) {
        try {
            var autoAnimTargets = document.querySelectorAll('.alpha-anim, .card, .service-item, .feature-item, .melnitsa-card, .melnitsa-step, .melnitsa-kpi, .melnitsa-product, .melnitsa-cta, footer .col-lg-3, footer .col-md-6');
            var seen = typeof WeakSet !== 'undefined' ? new WeakSet() : null;
            var canIO = typeof IntersectionObserver !== 'undefined';
            if (canIO && autoAnimTargets && autoAnimTargets.length) {
                var io = new IntersectionObserver(function (entries, obs) {
                    entries.forEach(function (entry) {
                        if (!entry.isIntersecting) return;
                        var el = entry.target;
                        if (seen && seen.has(el)) {
                            obs.unobserve(el);
                            return;
                        }
                        if (seen) seen.add(el);
                        try { el.classList.add('is-visible'); } catch (e) {}
                        obs.unobserve(el);
                    });
                }, { threshold: 0.14, rootMargin: '0px 0px -10% 0px' });

                for (var i = 0; i < autoAnimTargets.length; i++) {
                    var t = autoAnimTargets[i];
                    if (!t || !t.classList) continue;
                    if (t.classList.contains('wow')) continue;
                    if (!t.classList.contains('alpha-in')) t.classList.add('alpha-in');
                    if (i % 3 === 1) t.classList.add('alpha-in--delay-1');
                    if (i % 3 === 2) t.classList.add('alpha-in--delay-2');
                    io.observe(t);
                }
            }

            var liftTargets = document.querySelectorAll('.card, .service-item, .feature-item, .melnitsa-card, .melnitsa-step, .melnitsa-kpi, .melnitsa-product');
            if (liftTargets && liftTargets.length) {
                for (var j = 0; j < liftTargets.length; j++) {
                    var lt = liftTargets[j];
                    if (!lt || !lt.classList) continue;
                    lt.classList.add('alpha-hover-lift');
                }
            }
        } catch (e) {}
    }

var hasJQ = !!($ && $.fn);
    var $window = hasJQ ? $(window) : null;
    var $backToTop = hasJQ ? $('.back-to-top') : null;
    var $sticky = hasJQ ? $('.sticky-top') : null;
    var navbarEl = document.getElementById('mainNavbar');
    var backToTopEl = document.querySelector('.back-to-top');
    var stickyEls = document.querySelectorAll('.sticky-top');

    var scrollTicking = false;
    function onScrollUpdate() {
        scrollTicking = false;
        var y = window.pageYOffset || document.documentElement.scrollTop || 0;

        if (hasJQ && $sticky && $sticky.length) {
            $sticky.css('top', '0px');
        } else if (stickyEls && stickyEls.length) {
            for (var i = 0; i < stickyEls.length; i++) {
                stickyEls[i].style.top = '0px';
            }
        }

        if (hasJQ && $backToTop && $backToTop.length) {
            if (y > 300) {
                $backToTop.stop(true, true).fadeIn('slow', function () {
                    try { $(this).css('display', 'flex'); } catch (e) {}
                });
            } else {
                $backToTop.stop(true, true).fadeOut('slow');
            }
        } else if (backToTopEl) {
            backToTopEl.style.display = (y > 300) ? 'flex' : 'none';
        }

        if (navbarEl) {
            if (y > 10) {
                navbarEl.classList.add('scrolled');
            } else {
                navbarEl.classList.remove('scrolled');
            }
        }
    }

    function requestScrollUpdate() {
        if (scrollTicking) return;
        scrollTicking = true;
        if (window.requestAnimationFrame) {
            window.requestAnimationFrame(onScrollUpdate);
        } else {
            setTimeout(onScrollUpdate, 16);
        }
    }

    if (hasJQ && $window) {
        $window.on('scroll', requestScrollUpdate);
    } else {
        window.addEventListener('scroll', requestScrollUpdate, supportsPassive ? { passive: true } : false);
    }
    requestScrollUpdate();

    if (hasJQ) {
        var $dropdown = $(".dropdown");
        var $dropdownToggle = $(".dropdown-toggle");
        var $dropdownMenu = $(".dropdown-menu");
        var showClass = "show";

        function bindDropdownHover() {
            if (!$dropdown.length) return;

            if (window.matchMedia && window.matchMedia("(min-width: 992px)").matches) {
                $dropdown.off("mouseenter.alpha mouseleave.alpha");
                $dropdown.on("mouseenter.alpha", function () {
                    var $this = $(this);
                    $this.addClass(showClass);
                    $this.find($dropdownToggle).attr("aria-expanded", "true");
                    $this.find($dropdownMenu).addClass(showClass);
                });
                $dropdown.on("mouseleave.alpha", function () {
                    var $this = $(this);
                    $this.removeClass(showClass);
                    $this.find($dropdownToggle).attr("aria-expanded", "false");
                    $this.find($dropdownMenu).removeClass(showClass);
                });
            } else {
                $dropdown.off("mouseenter.alpha mouseleave.alpha");
            }
        }

        $window.on("load resize", bindDropdownHover);
        bindDropdownHover();
    }

    if (hasJQ && $backToTop) {
        $backToTop.on('click', function () {
            var easing = ($.easing && $.easing.easeInOutExpo) ? 'easeInOutExpo' : 'swing';
            var duration = reduceMotion ? 0 : 900;
            $('html, body').stop(true).animate({ scrollTop: 0 }, duration, easing);
            return false;
        });
    } else if (backToTopEl) {
        backToTopEl.addEventListener('click', function (e) {
            e.preventDefault();
            if (reduceMotion) {
                window.scrollTo(0, 0);
            } else {
                window.scrollTo({ top: 0, behavior: 'smooth' });
            }
        });
    }

function initReveal(){
  var reduce=!!(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var nodes=Array.prototype.slice.call(document.querySelectorAll('.section-title,.service-item,.feature-item,.team-item,.testimonial-item,.blog-item,.price-item,.fact-item,.contact-form'));
  nodes=nodes.filter(function(el){return el&&!(el.closest&&el.closest('.header-carousel'))});
  if(!nodes.length){return;}
  nodes.forEach(function(el){el.classList.add('reveal');if(el.classList.contains('service-item')||el.classList.contains('feature-item')||el.classList.contains('team-item')||el.classList.contains('testimonial-item')||el.classList.contains('blog-item')||el.classList.contains('price-item')){el.classList.add('hover-lift');}});
  if(reduce||!('IntersectionObserver'in window)){
    nodes.forEach(function(el){el.classList.add('is-visible');});
    return;
  }
  var obs=new IntersectionObserver(function(entries,observer){
    entries.forEach(function(e){
      if(e.isIntersecting){e.target.classList.add('is-visible');observer.unobserve(e.target);}
    });
  },{root:null,rootMargin:'0px 0px -10% 0px',threshold:0.12});
  nodes.forEach(function(el){obs.observe(el);});
}
initReveal();
var themeToggle = document.getElementById('theme-toggle');

    function updateToggleIcon(theme) {
        if (!themeToggle) return;
        var isDark = theme === 'dark';

        themeToggle.classList.toggle('btn-outline-light', isDark);
        themeToggle.classList.toggle('btn-outline-secondary', !isDark);
    }

    updateToggleIcon(currentTheme);

    if (themeToggle) {
        themeToggle.addEventListener('click', function () {
            currentTheme = currentTheme === 'dark' ? 'light' : 'dark';

            setTheme(currentTheme);
            updateToggleIcon(currentTheme);
        });
    }

    var langToggle = document.getElementById('lang-toggle');
    var langSwitcher = document.getElementById('lang-switcher');

    function ensureSwitcherVisible() {
        if (!langSwitcher) return;
        var navCollapse = document.getElementById('navbarCollapse');
        var mainNav = document.getElementById('mainNavbar');
        if (!navCollapse || !mainNav || !navCollapse.contains(langSwitcher)) return;
        var toolbar = langSwitcher.closest('.d-flex');
        if (!toolbar || !navCollapse.contains(toolbar)) return;
        var toggler = mainNav.querySelector('.navbar-toggler');
        if (!toggler) return;
        toggler.parentNode.insertBefore(toolbar, toggler);
        toolbar.className = 'd-flex align-items-center order-lg-last pe-lg-4 me-lg-2';
    }

    function setupLanguageSwitcher() {
        if (!langSwitcher || !window.AlphaI18n) return;
        ensureSwitcherVisible();
        var pageLang = (root.getAttribute('lang') || 'ru').toLowerCase();
        window.AlphaI18n.ensureGoogleScript(pageLang);
        var list = window.AlphaI18nLanguages || [];
        var menu = langSwitcher.querySelector('.dropdown-menu');
        if (!menu) return;
        menu.innerHTML = list.map(function (l) {
            return '<li><a class="dropdown-item" data-lang="' + l.code + '" href="#">' + l.label + '</a></li>';
        }).join('');
        var currentLang = window.AlphaI18n.getCurrentLang(pageLang);
        list.forEach(function (l) {
            if (l.code === currentLang && langToggle) langToggle.textContent = l.label;
        });
        if (langToggle) {
            var probe = document.createElement('span');
            probe.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap;font:' + getComputedStyle(langToggle).font;
            document.body.appendChild(probe);
            var maxW = 0;
            list.forEach(function (l) {
                probe.textContent = l.label;
                if (probe.offsetWidth > maxW) maxW = probe.offsetWidth;
            });
            document.body.removeChild(probe);
            var fixedW = (maxW + 58) + 'px';
            langToggle.style.width = fixedW;
            langToggle.style.minWidth = fixedW;
        }
        menu.querySelectorAll('.dropdown-item').forEach(function (item) {
            item.classList.toggle('active', item.getAttribute('data-lang') === currentLang);
            item.addEventListener('click', function (e) {
                e.preventDefault();
                var bsDD = bootstrap.Dropdown.getOrCreateInstance(langToggle);
                var target = window.AlphaI18n.normalize(item.getAttribute('data-lang'));
                if (target === currentLang) { bsDD.hide(); return; }
                bsDD.hide();
                window.AlphaI18n.applyGoogleLang(target);
            });
        });
    }

    setupLanguageSwitcher();

    var bgVideo = document.getElementById('bg-video');
    if (bgVideo) {
        try {
            bgVideo.autoplay = false;
            bgVideo.removeAttribute('autoplay');
            bgVideo.setAttribute('playsinline', '');
            bgVideo.preload = bgVideo.getAttribute('preload') || 'metadata';
            if (!bgVideo.paused) bgVideo.pause();
        } catch (e) {}
    }

    var chatbotLauncher = document.querySelector('.chatbot-launcher');
    var chatbotWidget = document.querySelector('.chatbot-widget');
    var chatbotMessages = chatbotWidget ? chatbotWidget.querySelector('#chatbot-messages') : null;
    var chatbotScrollArea = chatbotWidget ? chatbotWidget.querySelector('.chatbot-body') : null;
    var chatbotInput = document.getElementById('chatbot-input');
    var chatbotSend = document.getElementById('chatbot-send');
    var chatbotClose = chatbotWidget ? chatbotWidget.querySelector('[data-chatbot-close]') : null;
    var chatbotReset = chatbotWidget ? chatbotWidget.querySelector('[data-chatbot-reset]') : null;
    var chatbotSuggestions = chatbotWidget ? chatbotWidget.querySelectorAll('.chatbot-suggestion') : null;

    var chatbotExpand = chatbotWidget ? chatbotWidget.querySelector('[data-chatbot-expand]') : null;

    function toggleChatFullscreen() {
        if (!chatbotWidget || !chatbotExpand) return;

        var shouldExpand = !chatbotWidget.classList.contains('fullscreen');
        chatbotWidget.classList.toggle('fullscreen');

        var icon = chatbotExpand.querySelector('i');
        if (icon) {
            icon.classList.remove('bi-arrows-fullscreen', 'bi-arrows-angle-contract', 'bi-arrows-angle-expand');
            if (shouldExpand) {
                icon.classList.add('bi-arrows-angle-contract');
            } else {
                icon.classList.add('bi-arrows-fullscreen');
            }
        }
    }

    function isChatOpen() {
        return chatbotWidget && chatbotWidget.classList.contains('open');
    }

    
    function hideNavbarForOverlay() {
        try {
            if (!(window.matchMedia && window.matchMedia('(max-width: 575.98px)').matches)) return;
            var nav = document.getElementById('mainNavbar');
            if (nav) nav.classList.add('alpha-nav-hidden');
        } catch (e) {}
    }
    function showNavbarAfterOverlay() {
        try {
            var nav = document.getElementById('mainNavbar');
            if (nav) nav.classList.remove('alpha-nav-hidden');
        } catch (e) {}
    }

    function openChatbot() {
        if (!chatbotWidget) return;
        chatbotWidget.classList.add('open');
        chatbotWidget.setAttribute('aria-hidden', 'false');
        hideNavbarForOverlay();
        if (chatbotInput) chatbotInput.focus();
    }

    function closeChatbot() {
        if (!chatbotWidget) return;
        chatbotWidget.classList.remove('open');
        chatbotWidget.setAttribute('aria-hidden', 'true');
        showNavbarAfterOverlay();
        if (chatbotLauncher) chatbotLauncher.focus();
    }

    function scrollChatToBottom() {
        var target = chatbotScrollArea || chatbotMessages;
        if (!target) return;
        target.scrollTop = target.scrollHeight;
    }

    function appendMessage(role, text) {
        if (!chatbotMessages) return;
        var el = document.createElement('div');
        el.className = 'chatbot-message ' + (role === 'user' ? 'user' : 'bot');
        el.textContent = text;
        chatbotMessages.appendChild(el);
        scrollChatToBottom();
    }

    var _GREETINGS = {
        'ru': 'Здравствуйте! Я онлайн-помощник мельничного комплекса Alpha Mill. Выберите один из типовых вопросов или задайте свой.',
        'kk': 'Сәлем! Мен Alpha Mill диірменшілік кешенінің онлайн-көмекшісімін. Бір типтік сұрақты таңдаңыз немесе өз сұрағыңызды жазыңыз.',
        'en': 'Hello! I am the online assistant of Alpha Mill. Choose one of the typical questions or ask your own.',
        'zh-CN': '您好！我是 Alpha Mill 磨坊综合体的在线助手。请选择一个典型问题，或提出您自己的问题。',
        'de': 'Hallo! Ich bin der Online-Assistent des Mühlenbetriebs Alpha Mill. Wählen Sie eine der typischen Fragen oder stellen Sie Ihre eigene.',
        'fr': 'Bonjour\u00a0! Je suis l\'assistant en ligne du complexe meunière Alpha Mill. Choisissez l\'une des questions types ou posez la vôtre.',
        'it': 'Buongiorno! Sono l\'assistente online del mulino Alpha Mill. Scelga una delle domande tipiche o ponga la sua.',
        'sr': 'Здраво! Ја сам онлајн помоћник млинарског комплекса Alpha Mill. Изаберите једно од типичних питања или поставите своје.',
        'ja': 'こんにちは！Alpha Mill 製粉複合施設のオンラインアシスタントです。よくある質問を選ぶか、ご自身の質問を入力してください。',
        'es': '¡Hola! Soy el asistente en línea del complejo harinero Alpha Mill. Elija una de las preguntas típicas o formule la suya.',
        'pt': 'Olá! Sou o assistente online do complexo moageiro Alpha Mill. Escolha uma das perguntas típicas ou faça a sua própria.',
        'ar': 'مرحباً! أنا المساعد الإلكتروني لمجمع المطاحن Alpha Mill. اختر أحد الأسئلة النموذجية أو اطرح سؤالك الخاص.',
        'tr': 'Merhaba! Ben Alpha Mill değirmen kompleksinin çevrimiçi asistanıyım. Tipik sorulardan birini seçin veya kendi sorunuzu sorun.',
        'hi': 'नमस्ते! मैं Alpha Mill आटा चक्की परिसर का ऑनलाइन सहायक हूँ। कोई भी सामान्य प्रश्न चुनें या अपना प्रश्न लिखें।',
        'ko': '안녕하세요! 저는 Alpha Mill 제분 단지의 온라인 도우미입니다. 일반적인 질문 중 하나를 선택하거나 직접 질문을 입력하세요.',
        'uz': 'Salom! Men Alpha Mill tegirmon majmuasining onlayn yordamchisiman. Odatiy savollardan birini tanlang yoki o\'z savolingizni yozing.',
        'pl': 'Cześć! Jestem asystentem online kompleksu młynarskiego Alpha Mill. Wybierz jedno z typowych pytań lub zadaj własne.',
        'nl': 'Hallo! Ik ben de online assistent van het molencomplex Alpha Mill. Kies een van de typische vragen of stel uw eigen vraag.',
        'uk': 'Вітаю! Я онлайн-помічник млинарського комплексу Alpha Mill. Оберіть одне з типових питань або задайте своє.'
    };

    var _BOT_OFFLINE = {
        'ru': 'Спасибо за вопрос. Для детальной проработки рекомендуем связаться с менеджером по телефону +7 (707) 804-56-06 или оставить заявку через форму на сайте.',
        'kk': 'Сұрақ үшін рақмет. Менеджермен +7 (707) 804-56-06 телефоны арқылы хабарласыңыз немесе сайттағы форма арқылы өтінім қалдырыңыз.',
        'en': 'Thank you for your question. Please contact our manager at +7 (707) 804-56-06 or submit a request via the form on our website.',
        'zh-CN': '感谢您的提问。如需详细咨询，请致电 +7 (707) 804-56-06 联系我们的经理，或通过网站上的表格提交申请。',
        'de': 'Vielen Dank für Ihre Frage. Bitte kontaktieren Sie unseren Manager unter +7 (707) 804-56-06 oder hinterlassen Sie eine Anfrage über das Formular auf unserer Website.',
        'fr': 'Merci pour votre question. Pour une consultation détaillée, veuillez contacter notre responsable au +7 (707) 804-56-06 ou soumettre une demande via le formulaire sur notre site.',
        'it': 'Grazie per la sua domanda. Per una consulenza dettagliata, la preghiamo di contattare il nostro manager al +7 (707) 804-56-06 o di inviare una richiesta tramite il modulo sul nostro sito.',
        'sr': 'Хвала на питању. За детаљне консултације контактирајте нашег менаџера на +7 (707) 804-56-06 или оставите захтев путем обрасца на нашем сајту.',
        'ja': 'ご質問ありがとうございます。詳しいご相談は、+7 (707) 804-56-06 までお電話いただくか、ウェブサイトのフォームよりお申し込みください。',
        'es': 'Gracias por su pregunta. Para una consulta detallada, comuníquese con nuestro gerente al +7 (707) 804-56-06 o envíe una solicitud a través del formulario en nuestro sitio web.',
        'pt': 'Obrigado pela sua pergunta. Para uma consulta detalhada, entre em contato com nosso gerente pelo +7 (707) 804-56-06 ou envie uma solicitação através do formulário em nosso site.',
        'ar': 'شكراً على سؤالك. للحصول على استشارة مفصلة، يرجى التواصل مع مديرنا على الرقم +7 (707) 804-56-06 أو تقديم طلب عبر النموذج على موقعنا.',
        'tr': 'Sorunuz için teşekkürler. Ayrıntılı danışma için lütfen yöneticimizle +7 (707) 804-56-06 numaralı telefondan iletişime geçin veya web sitemizdeki form aracılığıyla başvuru bırakın.',
        'hi': 'आपके प्रश्न के लिए धन्यवाद। विस्तृत परामर्श के लिए कृपया +7 (707) 804-56-06 पर हमारे प्रबंधक से संपर्क करें या वेबसाइट पर फॉर्म के माध्यम से अनुरोध भेजें।',
        'ko': '질문해 주셔서 감사합니다. 자세한 상담은 +7 (707) 804-56-06으로 담당자에게 연락하시거나 웹사이트 양식을 통해 문의를 남겨주세요.',
        'uz': 'Savol uchun rahmat. Batafsil maslahat uchun +7 (707) 804-56-06 raqamiga menejerimizga murojaat qiling yoki veb-saytimizda shakl orqali so\'rov qoldiring.',
        'pl': 'Dziękujemy za pytanie. W celu szczegółowej konsultacji prosimy o kontakt z naszym menedżerem pod numerem +7 (707) 804-56-06 lub złożenie wniosku przez formularz na stronie.',
        'nl': 'Bedankt voor uw vraag. Voor een gedetailleerde consultatie kunt u contact opnemen met onze manager via +7 (707) 804-56-06 of een verzoek indienen via het formulier op onze website.',
        'uk': 'Дякуємо за питання. Для детальної консультації зверніться до менеджера за телефоном +7 (707) 804-56-06 або залиште заявку через форму на сайті.'
    };

    function getCurrentChatLang() {
        if (window.AlphaI18n && typeof window.AlphaI18n.getCurrentLang === 'function') {
            return window.AlphaI18n.getCurrentLang();
        }
        var l = document.documentElement.getAttribute('data-lang') || document.documentElement.lang || 'ru';
        return l.split(/[-_]/)[0] || 'ru';
    }

    function ensureGreeting() {
        if (!chatbotMessages) return;
        if (chatbotMessages.children && chatbotMessages.children.length) return;
        var lang = getCurrentChatLang();
        var greeting = _GREETINGS[lang] || _GREETINGS['ru'];
        appendMessage('bot', greeting);
    }

    function normalizeChatbotQuestion(input) {
        return (input || '').toString().toLowerCase().replace(/ё/g, 'е').replace(/[^a-z0-9а-я\s]+/g, ' ').replace(/\s+/g, ' ').trim();
    }

    function chatbotHasAny(text, needles) {
        for (var i = 0; i < needles.length; i++) {
            if (text.indexOf(needles[i]) !== -1) return true;
        }
        return false;
    }

    function getBotAnswer(question) {
        var q = normalizeChatbotQuestion(question);
        if (!q) {
            return 'Пожалуйста, сформулируйте вопрос или выберите вариант выше.';
        }
        var contactIntent = chatbotHasAny(q, ['контакт', 'телефон', 'почта', 'email', 'ватсап', 'whatsapp', 'как связаться', 'адрес', 'проехать']) || (q.indexOf('где') !== -1 && (q.indexOf('наход') !== -1 || q.indexOf('располож') !== -1));
        if (contactIntent) {
            return 'Отдел продаж: +7 (707) 804-56-06, info@alphater.kz. Адрес: Республика Казахстан, г. Кокшетау, промышленная зона Северная, проезд 4, здание 7.';
        }
        if (chatbotHasAny(q, ['кп', 'коммерчес', 'расчет', 'рассчит', 'цена', 'стоим', 'тариф', 'услов', 'договор'])) {
            return 'Коммерческое предложение рассчитывается под параметры партии (объём, сырьё, фасовка, график отгрузки). Оставьте запрос на странице «Запросить КП» или позвоните: +7 (707) 804-56-06.';
        }
        if (chatbotHasAny(q, ['производ', 'переработ', 'мельниц', 'цикл', 'мощност', 'очист', 'сушк', 'приемк', 'хранен', 'силос', 'тонн'])) {
            return 'Мельничный комплекс: 2 производственные линии. Цикл: приёмка и хранение → очистка и сушка (до 100 т/ч) → переработка → фасовка и отгрузка. Силосное хранение 30 000 т.';
        }
        if (chatbotHasAny(q, ['фасов', 'мешк', 'биг', 'упаков', 'отгруз', 'логист', 'жд', 'вагон', 'контейнер', 'авто'])) {
            return 'Фасуем в мешки и биг-беги. Отгрузка автотранспортом и по ЖД. Параметры и график согласуем заранее — оставьте запрос на КП.';
        }
        if (chatbotHasAny(q, ['качеств', 'документ', 'сертифик', 'паспорт', 'гост', 'анализ', 'лаб', 'лаборатор'])) {
            return 'Качество контролируется на каждом этапе: входной контроль, лабораторный анализ партий, сопроводительные документы.';
        }
        if (chatbotHasAny(q, ['кто вы', 'о вас', 'компан', 'холдинг', 'alpha mill', 'альфа милл'])) {
            return 'Alpha Mill — мельничный комплекс в составе агрологистической группы Alpha Terminal (г. Кокшетау). Две производственные линии, силосное хранение 30 000 т.';
        }
        if (chatbotHasAny(q, ['мисси', 'ценност', 'цель', 'план', 'развит', 'стратег'])) {
            return 'Цель Alpha Mill — стабильная переработка зерна и выпуск качественной продукции: кормовой и пищевой муки. Приоритеты: качество на каждом этапе, гибкость под запросы клиента, надёжность отгрузки авто и ЖД.';
        }
        return 'Уточните, что именно интересует: производство, фасовка, качество, условия или контакты — отвечу по сути.';
    }

    function handleUserQuestion(text) {
        var value = typeof text === 'string' ? text : (chatbotInput ? chatbotInput.value : '');
        if (!value || !value.trim()) return;
        var cleaned = value.trim();
        if (chatbotInput) chatbotInput.value = '';
        appendMessage('user', cleaned);

        var lang = getCurrentChatLang();
        var botEl = null;
        if (chatbotMessages) {
            botEl = document.createElement('div');
            botEl.className = 'chatbot-message bot';
            botEl.textContent = '…';
            chatbotMessages.appendChild(botEl);
            scrollChatToBottom();
        }

        fetch('/api/chatbot', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: cleaned, lang: lang })
        })
        .then(function (r) { return r.json(); })
        .then(function (d) {
            var answer = (d && d.answer) ? d.answer : (_BOT_OFFLINE[lang] || _BOT_OFFLINE['ru']);
            if (botEl) { botEl.textContent = answer; } else { appendMessage('bot', answer); }
            scrollChatToBottom();
        })
        .catch(function () {
            var answer = lang !== 'ru'
                ? (_BOT_OFFLINE[lang] || _BOT_OFFLINE['en'])
                : getBotAnswer(cleaned);
            if (botEl) { botEl.textContent = answer; } else { appendMessage('bot', answer); }
            scrollChatToBottom();
        });
    }

    function initChatbotSuggestions() {
        var sugContainer = chatbotWidget ? chatbotWidget.querySelector('.chatbot-suggestions') : null;
        if (!sugContainer) return;
        var lang = getCurrentChatLang();
        fetch('/api/chatbot/suggestions?lang=' + encodeURIComponent(lang), { cache: 'no-store' })
            .then(function (r) { return r.json(); })
            .then(function (d) {
                if (!d || !d.suggestions || !d.suggestions.length) return;
                sugContainer.innerHTML = '';
                d.suggestions.forEach(function (sug) {
                    var btn = document.createElement('button');
                    btn.type = 'button';
                    btn.className = 'chatbot-suggestion';
                    btn.textContent = sug.text;
                    btn.addEventListener('click', function () {
                        openChatbot();
                        ensureGreeting();
                        handleUserQuestion(sug.text);
                    });
                    sugContainer.appendChild(btn);
                });
            })
            .catch(function () {});
    }

    initChatbotSuggestions();

    if (chatbotLauncher && chatbotWidget) {
        chatbotLauncher.addEventListener('click', function () {
            if (isChatOpen()) {
                closeChatbot();
            } else {
                openChatbot();
                ensureGreeting();
                initChatbotSuggestions();
            }
        });
    }

    if (chatbotClose) {
        chatbotClose.addEventListener('click', function () {
            closeChatbot();
        });
    }

    if (chatbotReset && chatbotMessages) {
        chatbotReset.addEventListener('click', function () {
            chatbotMessages.innerHTML = '';
            ensureGreeting();
        });
    }

    if (chatbotSend && chatbotInput) {
        chatbotSend.addEventListener('click', function () {
            handleUserQuestion();
        });
        chatbotInput.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                handleUserQuestion();
            }
        });
    }

    if (chatbotSuggestions && chatbotSuggestions.length) {
        chatbotSuggestions.forEach(function (btn) {
            btn.addEventListener('click', function () {
                var q = btn.getAttribute('data-chatbot-suggestion') || btn.textContent || '';
                openChatbot();
                ensureGreeting();
                handleUserQuestion(q);
            });
        });
    }

    if (chatbotExpand) {
        chatbotExpand.addEventListener('click', function (e) {
            e.stopPropagation();
            toggleChatFullscreen();
        });
    }

    if (chatbotWidget) {
        chatbotWidget.addEventListener('click', function (e) {
            var target = e.target;

            var btn = target && target.closest('[data-chatbot-expand]');
            if (btn) {
                e.stopPropagation();
                toggleChatFullscreen();
            }
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && isChatOpen()) {
            closeChatbot();
        }
    });

    document.addEventListener('click', function (e) {
        if (!isChatOpen()) return;
        var target = e.target;
        if (!target) return;
        if (chatbotWidget && chatbotWidget.contains(target)) return;
        if (chatbotLauncher && chatbotLauncher.contains(target)) return;

        if (themeToggle && themeToggle.contains(target)) return;
        var mab = target.closest ? target.closest('.mobile-action-bar') : null;
        if (mab) return;
        closeChatbot();
    });

    function setActiveNav() {
        try {
            var file = (window.location.pathname.split('/').pop() || 'index.html');
            var hash = (window.location.hash || '');
            var nav = document.querySelector('#mainNavbar .navbar-nav');
            if (!nav) return;

            nav.querySelectorAll('.nav-link, .dropdown-item').forEach(function (a) {
                a.classList.remove('active');
                a.removeAttribute('aria-current');
            });

            function activate(el, ariaCurrent) {
                if (!el) return;
                el.classList.add('active');
                if (ariaCurrent) el.setAttribute('aria-current', ariaCurrent);
            }

            function activateTop(href) {
                activate(nav.querySelector('a.nav-link[href="' + href + '"]'), 'page');
            }

            if (!file) file = 'index.html';

            if (file === 'index.html') { activateTop('index.html'); return; }
            if (file === '#') { activateTop('#'); return; }
            if (file === 'service.html') { activateTop('service.html'); return; }
            if (file === 'feature.html') { activateTop('feature.html'); return; }
            if (file === 'price.html') { activateTop('price.html'); return; }
            if (file === 'quote.html') { activate(nav.querySelector('a.nav-link[href="quote.html"]'), 'page'); return; }
            if (file === 'about.html') { activateTop('about.html'); return; }
            if (file === 'contact.html') { activateTop('contact.html'); return; }
            if (file === 'melnitsa.html') { activateTop('index.html'); return; }

            var direct = nav.querySelector('a.nav-link[href="' + file + '"]');
            if (direct) activate(direct, 'page');
        } catch (e) {
        }
    }

    function initServiceFilters() {
        var buttons = document.querySelectorAll('.service-filter-btn');
        var row = document.querySelector('.row.g-4');
        if (!buttons.length || !row) return;

        function setBtnActive(filter) {
            buttons.forEach(function (b) {
                if (b.getAttribute('data-filter') === filter) b.classList.add('active');
                else b.classList.remove('active');
            });
        }

        function applyFilter(filter) {
            var cols = row.querySelectorAll('[data-dir]');
            cols.forEach(function (c) {
                var dirs = (c.getAttribute('data-dir') || '').split(/\s+/).filter(Boolean);
                var show = (filter === 'all') || dirs.indexOf(filter) !== -1;
                c.style.display = show ? '' : 'none';
            });
            setBtnActive(filter);
        }

        buttons.forEach(function (b) {
            b.addEventListener('click', function () {
                var f = b.getAttribute('data-filter') || 'all';
                applyFilter(f);
            });
        });

        var hash = (window.location.hash || '').replace('#', '');
        var map = { farmers: 'farmers', traders: 'traders', logistics: 'terminal' };
        if (hash && map[hash]) applyFilter(map[hash]);
        else applyFilter('all');
    }

    function getDirectionFromPath() {
        try {
            var p = (window.location && window.location.pathname) ? window.location.pathname.toLowerCase() : '';
            if (p.indexOf('alpha-mill') !== -1) return 'Мельница';
            if (p.indexOf('dry-port') !== -1) return 'Alpha Terminal';
            if (p.indexOf('melnitsa') !== -1 || p.indexOf('melnica') !== -1) return 'Мельница';
        } catch (e) {}
        return null;
    }

    function normalizeDirection(value) {
        var v = String(value || '').trim();
        if (!v) return null;
        if (v === 'Альфа Милл') return 'Мельница';
        if (v === 'Сухой порт') return 'Alpha Terminal';
        return v;
    }

    function getPreferredDirection() {

        try {
            var params = new URLSearchParams(window.location.search || '');
            var d = params.get('dir');
            if (d) {
                d = d.toLowerCase();
                if (d === 'alpha' || d === 'terminal' || d === 'alpha-mill') return 'Мельница';
                if (d === 'dry' || d === 'dry-port' || d === 'port') return 'Alpha Terminal';
                if (d === 'mill' || d === 'melnitsa' || d === 'melnica') return 'Мельница';
            }
        } catch (e) {}

        try {
            var bd = document.body && document.body.getAttribute('data-direction');
            if (bd) {
                bd = bd.toLowerCase();
                if (bd === 'alpha') return 'Мельница';
                if (bd === 'dry') return 'Alpha Terminal';
                if (bd === 'mill') return 'Мельница';
            }
        } catch (e) {}

        var fromPath = getDirectionFromPath();
        if (fromPath) return fromPath;

        try {
            var s = sessionStorage.getItem('melnitsa-preferred-direction');
            if (s) return normalizeDirection(s);
        } catch (e) {}

        return null;
    }

    function initDirectionPreferenceCapture() {

	        document.addEventListener('click', function (e) {
	            var el = e.target.closest ? e.target.closest('[data-direction]') : null;
	            if (!el) return;
	            var dir = normalizeDirection(el.getAttribute('data-direction')) || el.getAttribute('data-direction');
	            if (!dir) return;
	            try { sessionStorage.setItem('melnitsa-preferred-direction', dir); } catch (e) {}
	        }, true);

        try {
            var current = getPreferredDirection();
            if (current) sessionStorage.setItem('melnitsa-preferred-direction', current);
        } catch (e) {}
    }

    function epochMs() {
        try { return Date.now(); } catch (e) { return (new Date()).getTime(); }
    }

    function newToken() {
        try { return Math.random().toString(36).slice(2) + epochMs().toString(36); } catch (e) { return String(epochMs()); }
    }

    function ensureFormGuard(form) {
        if (!form) return null;

        var started = '';
        var token = '';

        try { started = form.getAttribute('data-form-started') || ''; } catch (e) {}
        try { token = form.getAttribute('data-form-token') || ''; } catch (e) {}

        if (!started) {
            started = String(epochMs());
            try { form.setAttribute('data-form-started', started); } catch (e) {}
        }
        if (!token) {
            token = newToken();
            try { form.setAttribute('data-form-token', token); } catch (e) {}
        }

        function upsert(name, value) {
            var el = null;
            try { el = form.querySelector('input[name="' + name + '"]'); } catch (e) { el = null; }
            if (!el) {
                el = document.createElement('input');
                el.type = 'hidden';
                el.name = name;
                form.appendChild(el);
            }
            el.value = value;
            return el;
        }

        upsert('form_started', started);
        upsert('form_token', token);

        return { started: started, token: token };
    }

    function resetFormGuard(form) {
        if (!form) return null;
        var started = String(epochMs());
        var token = newToken();
        try { form.setAttribute('data-form-started', started); } catch (e) {}
        try { form.setAttribute('data-form-token', token); } catch (e) {}
        return ensureFormGuard(form);
    }

    function applyGuardToPayload(form, payload) {
        if (!payload) return payload;
        var g = ensureFormGuard(form);
        if (!g) return payload;
        payload.form_started = g.started;
        payload.form_token = g.token;
        return payload;
    }

    function analyticsEvent(name, params) {
        try {
            if (window.alphaAnalytics && typeof window.alphaAnalytics.event === 'function') {
                window.alphaAnalytics.event(name, params || {});
            }
        } catch (e) {}
    }

    function analyticsGoal(name, params) {
        try {
            if (window.alphaAnalytics && typeof window.alphaAnalytics.goal === 'function') {
                window.alphaAnalytics.goal(name, params || {});
            }
        } catch (e) {}
    }

    function analyticsLead(formName, params) {
        try {
            if (window.alphaAnalytics && typeof window.alphaAnalytics.lead === 'function') {
                window.alphaAnalytics.lead(formName, params || {});
                return;
            }
        } catch (e) {}
        analyticsEvent('generate_lead', params || {});
        analyticsGoal('lead_submit', params || {});
    }
    function sendLeadPayload(payload, cb) {
        var url = '/api/lead';
        var done = typeof cb === 'function' ? cb : function () {};

        try {
            var xhr = new XMLHttpRequest();
            xhr.open('POST', url, true);
            xhr.setRequestHeader('Content-Type', 'application/json;charset=UTF-8');
            xhr.onreadystatechange = function () {
                if (xhr.readyState !== 4) return;
                var ok = xhr.status >= 200 && xhr.status < 300;
                done(ok, xhr.responseText);
            };
            xhr.send(JSON.stringify(payload || {}));
            return;
        } catch (e) {}

        done(false, null);
    }

    function saveLeadFallback(key, payload) {
        if (!key) return;
        var existing = [];
        try {
            existing = JSON.parse(localStorage.getItem(key) || '[]');
            if (!Array.isArray(existing)) existing = [];
        } catch (err) {
            existing = [];
        }
        existing.unshift(payload);
        try {
            localStorage.setItem(key, JSON.stringify(existing));
        } catch (err) {}
    }

function alphaLeadId(p) {
        try {
            if (p && p.id) return String(p.id);
            if (p && p.ts) return String(p.ts);
            return JSON.stringify(p || {});
        } catch (e) { return ''; }
    }

    function alphaNewLeadId() {
        try {
            return 'l' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
        } catch (e) { return 'l' + String(Date.now()); }
    }

    function setAlertState(el, text, kind) {
        if (!el) return;
        if (typeof text === 'string') el.textContent = text;
        var k = kind || 'success';
        el.classList.remove('alert-success', 'alert-warning', 'alert-danger');
        el.classList.add(k === 'danger' ? 'alert-danger' : (k === 'warning' ? 'alert-warning' : 'alert-success'));
    }

    function showAlertEl(el, text, kind, autoHideMs) {
        if (!el) return;
        setAlertState(el, text, kind);
        el.classList.remove('d-none');
        if (autoHideMs && autoHideMs > 0) {
            window.setTimeout(function () {
                try { el.classList.add('d-none'); } catch (e) {}
            }, autoHideMs);
        }
    }

    function hideAlertEl(el) {
        if (!el) return;
        try { el.classList.add('d-none'); } catch (e) {}
    }

    function flushLeadFallback(key) {
        if (!key) return;
        if (!window.__alphaLeadFlushLocks) window.__alphaLeadFlushLocks = {};
        if (window.__alphaLeadFlushLocks[key]) return;
        window.__alphaLeadFlushLocks[key] = true;

        var queue = [];
        try {
            queue = JSON.parse(localStorage.getItem(key) || '[]');
            if (!Array.isArray(queue)) queue = [];
        } catch (e) {
            queue = [];
        }

        if (!queue.length) {
            window.__alphaLeadFlushLocks[key] = false;
            return;
        }

        var work = queue.slice().reverse();

        function removeOneSent(item) {
            try {
                var cur = JSON.parse(localStorage.getItem(key) || '[]');
                if (!Array.isArray(cur)) cur = [];
                var tid = alphaLeadId(item);
                for (var i = 0; i < cur.length; i++) {
                    if (alphaLeadId(cur[i]) === tid) {
                        cur.splice(i, 1);
                        break;
                    }
                }
                localStorage.setItem(key, JSON.stringify(cur));
                return cur;
            } catch (e) { return null; }
        }

        function step() {
            if (!work.length) {
                window.__alphaLeadFlushLocks[key] = false;
                return;
            }

            var item = work.shift();
            sendLeadPayload(item, function (ok) {
                if (!ok) {
                    window.__alphaLeadFlushLocks[key] = false;
                    return;
                }
                removeOneSent(item);
                step();
            });
        }

        step();
    }

    function flushAllLeadFallbacks() {
        flushLeadFallback(leadKey('quick_quotes'));flushLeadFallback(leadKey('contact_requests'))
        flushLeadFallback(leadKey('events'));
    }

    function leadKey(name) {
        return leadSiteKey + '_' + name;
    }

    function getUtmParams() {
        var out = {};
        try {
            var u = new URL(window.location.href);
            var keys = ['utm_source','utm_medium','utm_campaign','utm_term','utm_content'];
            keys.forEach(function (k) {
                var v = u.searchParams.get(k);
                if (v) out[k] = v;
            });
        } catch (e) {}
        return out;
    }

    function trackEvent(name, extra) {
        var now = Date.now();
        try {
            var last = sessionStorage.getItem(leadKey('evt_' + name));
            if (last && now - parseInt(last, 10) < 5000) return;
            sessionStorage.setItem(leadKey('evt_' + name), String(now));
        } catch (e) {}

        var payload = {
            type: 'event',
            site: leadSiteKey,
            event: name,
            page: (document.body && document.body.getAttribute('data-page')) || (window.location.pathname.split('/').pop() || ''),
            href: window.location.href,
            ref: document.referrer || '',
            ts: new Date().toISOString(),
            utm: getUtmParams()
        };
        if (extra && typeof extra === 'object') {
            try {
                for (var k in extra) payload[k] = extra[k];
            } catch (e) {}
        }

        analyticsEvent(name, extra || {});
        if (name === 'quote_modal_open') analyticsGoal('quote_modal_open');
        if (name === 'phone_click') analyticsGoal('phone_click', extra || {});
        if (name === 'wa_click') analyticsGoal('wa_click', extra || {});
        if (name === 'mab_quote') analyticsGoal('mab_quote');
        if (name === 'mab_chat') analyticsGoal('mab_chat');

        sendLeadPayload(payload, function (ok) {
            if (!ok) saveLeadFallback(leadKey('events'), payload);
        });
    }

    var _quoteCtaInited = false;
    function initQuoteCtaInterceptor() {
        if (_quoteCtaInited) return;
        _quoteCtaInited = true;
        function shouldUseModal() {
            try {
                return window.matchMedia && window.matchMedia('(max-width: 991.98px)').matches;
            } catch (e) {
                return false;
            }
        }

        function openQuoteModal() {
            var el = document.getElementById('quickQuoteModal');
            if (!el || !window.bootstrap || !bootstrap.Modal) return false;
            try {
                bootstrap.Modal.getOrCreateInstance(el).show();
                trackEvent('quote_modal_open');
                return true;
            } catch (e) {
                return false;
            }
        }

        document.addEventListener('click', function (e) {
            var t = e.target;
            if (!t) return;
            var a = t.closest('a');
            if (!a) return;
            var href = a.getAttribute('href') || '';
            if (!href) return;
            if (e.defaultPrevented) return;
            if (e.button !== 0) return;
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;

            var isQuote = a.classList.contains('nav-cta') || /(^|\/)(quote\.html)(\?|#|$)/.test(href);
            if (!isQuote) return;

            if (shouldUseModal() && openQuoteModal()) {
                e.preventDefault();
                try {
                    var nav = document.getElementById('navbarCollapse');
                    if (nav && nav.classList.contains('show') && window.bootstrap && bootstrap.Collapse) {
                        bootstrap.Collapse.getOrCreateInstance(nav).hide();
                    }
                } catch (e2) {}
            }
        }, { passive: false });
    }

    var _mobileBarInited = false;
    function initMobileActionBar() {
        if (_mobileBarInited) return;
        _mobileBarInited = true;

        var bar = document.createElement('div');
        bar.className = 'mobile-action-bar';
        bar.setAttribute('role', 'navigation');
        bar.setAttribute('aria-label', 'Быстрые действия');
        try { bar.style.display = 'none'; } catch (e) {}

        var phone = '+77078045606';
        try {
            var navPhone = document.querySelector('.nav-phone');
            if (navPhone) {
                var href = navPhone.getAttribute('href') || '';
                if (href.indexOf('tel:') === 0) phone = href.replace('tel:', '') || phone;
            }
        } catch (e) {}

        bar.innerHTML = ''
            + '<a class="mab-btn" href="tel:' + phone + '" aria-label="Позвонить"><i class="bi bi-telephone"></i><span>Звонок</span></a>'
            + '<button class="mab-btn primary" type="button" data-action="quote" aria-label="Запросить КП"><i class="bi bi-file-earmark-text"></i><span>КП</span></button>'
            + '<button class="mab-btn" type="button" data-action="support" aria-label="Поддержка"><i class="bi bi-chat-dots"></i><span>Чат</span></button>';

        document.body.appendChild(bar);

        function sync() {
            var on = false;
            try { on = window.matchMedia && window.matchMedia('(max-width: 575.98px)').matches; } catch (e) {}
            try { bar.style.display = on ? 'flex' : 'none'; } catch (e) {}
            if (on) document.body.classList.add('alpha-has-mobile-bar');
            else document.body.classList.remove('alpha-has-mobile-bar');
        }

        var raf = 0;
        function scheduleSync() {
            if (raf) return;
            raf = requestAnimationFrame(function () {
                raf = 0;
                sync();
            });
        }

        window.addEventListener('resize', scheduleSync);
        window.addEventListener('orientationchange', scheduleSync);
        sync();

        bar.addEventListener('click', function (e) {
            var t = e.target;
            if (!t) return;
            while (t && t !== bar && !(t.getAttribute && t.getAttribute('data-action'))) { t = t.parentNode; }
            var btn = (t && t.getAttribute && t.getAttribute('data-action')) ? t : null;
            if (!btn) return;
            if (e && e.stopPropagation) e.stopPropagation();

            var action = btn.getAttribute('data-action');
            if (action === 'quote') {
                e.preventDefault();
                var el = document.getElementById('quickQuoteModal');
                if (el && window.bootstrap && bootstrap.Modal) {
                    try { bootstrap.Modal.getOrCreateInstance(el).show(); } catch (e2) {}
                } else {
                    window.location.href = 'quote.html';
                }
                trackEvent('mab_quote');
                return;
            }

            if (action === 'support') {
                e.preventDefault();
                var opened = false;
                try { ensureGreeting(); openChatbot(); opened = isChatOpen(); } catch (e2) {}
                if (!opened) {
                    var launcher = document.querySelector('.chatbot-launcher');
                    if (launcher) {
                        try { launcher.click(); } catch (e3) {}
                    }
                }
                if (!opened) {
                    try {
                        var w = document.querySelector('.chatbot-widget');
                        if (w) {
                            w.classList.add('open');
                            w.setAttribute('aria-hidden', 'false');
                            w.style.display = 'flex';
                            var inp = w.querySelector('.chatbot-input textarea');
                            if (inp) inp.focus();
                        }
                    } catch (e4) {}
                }
                trackEvent('mab_chat');
                return;
            }
        });

        var tel = bar.querySelector('a[href^="tel:"]');
        if (tel) {
            tel.addEventListener('click', function () {
                trackEvent('phone_click', { value: phone });
            });
        }
    }

function initQuickQuote() {
        var forms = [];
        try {
            var list = document.querySelectorAll('form[data-quick-quote="1"]');
            for (var i = 0; i < list.length; i++) forms.push(list[i]);
        } catch (e) {}

        var modalForm = document.getElementById('quick-quote-form');
        if (modalForm && forms.indexOf(modalForm) === -1) forms.push(modalForm);

        if (!forms.length) return;

        var modalEl = document.getElementById('quickQuoteModal');

        function getAlertFor(form) {
            var id = null;
            try { id = form.getAttribute('data-alert-id'); } catch (e) {}
            if (!id && form === modalForm) id = 'quick-quote-alert';
            if (!id) return null;
            return document.getElementById(id);
        }

        function getPreferredDirection() {
            try { return localStorage.getItem('melnitsa_preferred_direction') || ''; } catch (e) { return ''; }
        }

        function setPreferredDirection(val) {
            try { if (val) localStorage.setItem('melnitsa_preferred_direction', val); } catch (e) {}
        }

        function applyPreferred(form) {
            try {
                var preferred = getPreferredDirection();
                if (preferred && form.elements && form.elements.direction) {
                    form.elements.direction.value = preferred;
                }
            } catch (e) {}
        }

        if (modalEl) {
            modalEl.addEventListener('shown.bs.modal', function () {
                var a = getAlertFor(modalForm);
                hideAlertEl(a);
                if (modalForm) modalForm.classList.remove('was-validated');
                if (modalForm) applyPreferred(modalForm);
                resetFormGuard(modalForm);
                hideNavbarForOverlay();
            });
            modalEl.addEventListener('hidden.bs.modal', function () {
                showNavbarAfterOverlay();
            });
        }

        function setBusy(form, busy) {
            try {
                var btn = form.querySelector('button[type="submit"]');
                if (!btn) return;
                if (busy) {
                    btn.setAttribute('disabled', 'disabled');
                    btn.setAttribute('aria-disabled', 'true');
                } else {
                    btn.removeAttribute('disabled');
                    btn.removeAttribute('aria-disabled');
                }
            } catch (e) {}
        }

        for (var fi = 0; fi < forms.length; fi++) {
            (function (form) {
                if (!form) return;

                applyPreferred(form);

                ensureFormGuard(form);

                form.addEventListener('change', function () {
                    try {
                        if (form.elements && form.elements.direction && form.elements.direction.value) {
                            setPreferredDirection(form.elements.direction.value);
                        }
                    } catch (e) {}
                });

                form.addEventListener('submit', function (e) {
                    e.preventDefault();

                    var alertEl = getAlertFor(form);
                    hideAlertEl(alertEl);

                    if (form.classList) form.classList.add('was-validated');
                    if (typeof form.checkValidity === 'function' && !form.checkValidity()) {
                        showAlertEl(alertEl, 'Проверьте поля формы и попробуйте снова.', 'warning', 5000);
                        return;
                    }

                    var website = (form.elements.website && form.elements.website.value ? form.elements.website.value.trim() : '');
                    if (website) return;

                    var name = (form.elements.name && form.elements.name.value ? form.elements.name.value.trim() : '');
                    var phone = (form.elements.phone && form.elements.phone.value ? form.elements.phone.value.trim() : '');
                    var direction = (form.elements.direction && form.elements.direction.value ? form.elements.direction.value.trim() : '');
                    var message = (form.elements.message && form.elements.message.value ? form.elements.message.value.trim() : '');

                    var payload = {
                        id: alphaNewLeadId(),
                        type: 'quick_quote',
                        site: leadSiteKey,
                        name: name,
                        phone: phone,
                        direction: direction,
                        message: message,
                        page: (window.location && window.location.pathname) ? window.location.pathname.split('/').pop() : '',
                        ts: new Date().toISOString()
                    };

                    payload = applyGuardToPayload(form, payload);

                    showAlertEl(alertEl, 'Отправляем заявку…', 'warning', 0);
                    setBusy(form, true);

                    sendLeadPayload(payload, function (ok) {
                        setBusy(form, false);

                        if (ok) {
                            showAlertEl(alertEl, 'Спасибо! Заявка отправлена. Мы свяжемся с вами.', 'success', 7000);
                            if(typeof showToast==='function')showToast('Заявка отправлена. Мы свяжемся с вами в ближайшее время.','success','Заявка принята');
                            trackEvent('lead_submit', { form: 'quick_quote' });
                    analyticsLead('quick_quote', { site: leadSiteKey, page: payload.page || '', direction: direction || '' });
                            try { form.reset(); } catch (e) {}
                            if (form.classList) form.classList.remove('was-validated');
                            applyPreferred(form);
                            return;
                        }

                        saveLeadFallback(leadKey('quick_quotes'), payload);
                        showAlertEl(alertEl, 'Не удалось отправить сейчас. Заявка сохранена на устройстве и будет отправлена автоматически при появлении интернета.', 'warning', 9000);
                        if(typeof showToast==='function')showToast('Заявка сохранена на устройстве и будет отправлена автоматически.','error','Нет связи');
                    });
                });
            })(forms[fi]);
        }
    }

    function preventEmptyLinks() {
        document.addEventListener('click', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('a') : null;
            if (!a) return;
            if (a.getAttribute('href') === '#') {
                e.preventDefault();
            }
        });
    }
    function initPlaceholderLinks() {
        var buttons = document.querySelectorAll('.alpha-placeholder-link');
        if (!buttons || !buttons.length) return;
        if (typeof bootstrap === 'undefined' || !bootstrap.Toast) return;

        var container = document.getElementById('alpha-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'alpha-toast-container';
            container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
            container.style.zIndex = '1085';
            document.body.appendChild(container);
        }

        function showToast(text) {
            var toastEl = document.createElement('div');
            toastEl.className = 'toast align-items-center text-bg-dark border-0';
            toastEl.setAttribute('role', 'alert');
            toastEl.setAttribute('aria-live', 'assertive');
            toastEl.setAttribute('aria-atomic', 'true');
            toastEl.innerHTML = '<div class="d-flex"><div class="toast-body">' + text + '</div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Закрыть"></button></div>';
            container.appendChild(toastEl);

            var toast = new bootstrap.Toast(toastEl, { delay: 2600 });
            toastEl.addEventListener('hidden.bs.toast', function () {
                toastEl.remove();
            });
            toast.show();
        }

        buttons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                showToast('Ссылка будет добавлена после запуска публичных аккаунтов.');
            });
        });
    }

function initVideoSoundDefaults() {
    var video = document.getElementById("bg-video");
    if (!video) return;
    try { video.muted = false; } catch (e) {}
    try { video.defaultMuted = false; } catch (e) {}
    try { video.volume = 1; } catch (e) {}
}

function initNavOpenState() {
    var collapse = document.getElementById('navbarCollapse');
    if (!collapse || !collapse.addEventListener) return;

    function sync() {
        if (!document.body) return;
        if (collapse.classList && collapse.classList.contains('show')) document.body.classList.add('nav-open');
        else document.body.classList.remove('nav-open');
    }

    collapse.addEventListener('shown.bs.collapse', sync);
    collapse.addEventListener('hidden.bs.collapse', sync);
    sync();

    function bindCloseOnLinkClick() {
        try {
            collapse.addEventListener('click', function (e) {
                var a = e.target && e.target.closest ? e.target.closest('a') : null;
                if (!a) return;
                if (!collapse.classList || !collapse.classList.contains('show')) return;
                if (a.classList && a.classList.contains('dropdown-toggle')) return;
                var href = a.getAttribute('href') || '';
                if (!href || href === '#') return;
                try {
                    if (window.bootstrap && window.bootstrap.Collapse) {
                        var inst = window.bootstrap.Collapse.getInstance(collapse) || new window.bootstrap.Collapse(collapse, { toggle: false });
                        inst.hide();
                    }
                } catch (e2) {}
            });
        } catch (e) {}
    }

    bindCloseOnLinkClick();
}

     
    function initMobileNavLayout() {
        var nav = document.getElementById('mainNavbar');
        var collapse = document.getElementById('navbarCollapse');
        if (!nav || !collapse) return;
        var utilBar = collapse.querySelector('.d-flex.align-items-center');
        if (!utilBar) return;

        var moved = false;
        var toggler = nav.querySelector('.navbar-toggler');
        var brand = nav.querySelector('.navbar-brand');
        var wrapper = null;

        function sync() {
            var isMobile = window.matchMedia && window.matchMedia('(max-width: 991.98px)').matches;
            if (isMobile && !moved) {
                 
                wrapper = document.createElement('div');
                wrapper.className = 'alpha-nav-row';
                 
                if (brand) wrapper.appendChild(brand);
                utilBar.classList.add('alpha-util-bar');
                wrapper.appendChild(utilBar);
                if (toggler) wrapper.appendChild(toggler);
                 
                nav.insertBefore(wrapper, nav.firstChild);
                moved = true;
            } else if (!isMobile && moved) {
                 
                if (brand) nav.insertBefore(brand, wrapper);
                collapse.appendChild(utilBar);
                utilBar.classList.remove('alpha-util-bar');
                if (toggler) nav.insertBefore(toggler, collapse);
                if (wrapper && wrapper.parentNode) wrapper.parentNode.removeChild(wrapper);
                wrapper = null;
                moved = false;
            }
        }

        sync();
        window.addEventListener('resize', function () { requestAnimationFrame(sync); });
    }

    initMobileNavLayout();
    initNavOpenState();
    initVideoSoundDefaults();
    preventEmptyLinks();
    initPlaceholderLinks();

    setActiveNav();
    flushAllLeadFallbacks();
    window.addEventListener('hashchange', setActiveNav);
    window.addEventListener('popstate', setActiveNav);
    window.addEventListener('online', flushAllLeadFallbacks);
    initServiceFilters();
    initDirectionPreferenceCapture();
    initQuickQuote();
initQuoteCtaInterceptor();
    initMobileActionBar();
    markLoaded();

});

function showToast(message, type, title) {
    type = type || 'info';
    var container = document.querySelector('.alpha-toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'alpha-toast-container';
        document.body.appendChild(container);
    }
    
    var icons = {
        success: '✓',
        error: '✕',
        info: 'i'
    };
    
    var titles = {
        success: title || 'Успешно',
        error: title || 'Ошибка',
        info: title || 'Информация'
    };
    
    var toast = document.createElement('div');
    toast.className = 'alpha-toast toast-' + type;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'polite');
    
    toast.innerHTML = 
        '<div class="alpha-toast-icon">' + icons[type] + '</div>' +
        '<div class="alpha-toast-body">' +
            '<div class="alpha-toast-title">' + titles[type] + '</div>' +
            '<div class="alpha-toast-message">' + message + '</div>' +
        '</div>' +
        '<button class="alpha-toast-close" aria-label="Закрыть" type="button">&times;</button>';
    
    container.appendChild(toast);
    
    var closeBtn = toast.querySelector('.alpha-toast-close');
    var autoCloseTimer;
    
    function removeToast() {
        clearTimeout(autoCloseTimer);
        toast.classList.add('toast-removing');
        setTimeout(function() {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
            if (container.children.length === 0 && container.parentNode) {
                container.parentNode.removeChild(container);
            }
        }, 250);
    }
    
    closeBtn.addEventListener('click', removeToast);
    
    autoCloseTimer = setTimeout(removeToast, 5000);
}

if (typeof window !== 'undefined') {
    window.showToast = showToast;
}
