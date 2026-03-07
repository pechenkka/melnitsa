(function (window, document) {
  'use strict';

  var STORAGE_KEY = 'alpha-lang';
  var COOKIE_MAX_AGE = 60 * 60 * 24 * 365 * 10;
  var GOOGTRANS_COOKIE = 'googtrans';
  var activePack = {};
  var observer = null;
  var ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
  var packCache = Object.create(null);
  var pendingPackRequests = Object.create(null);
  var ignoredTextNodes = new WeakSet();
  var ignoredAttributeMutations = new WeakMap();

  function setCookie(name, value) {
    try {
      document.cookie = name + '=' + encodeURIComponent(value) + '; path=/; max-age=' + COOKIE_MAX_AGE;
    } catch (e) {}
  }

  function getCookie(name) {
    try {
      var m = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]+)'));
      return m ? decodeURIComponent(m[1]) : '';
    } catch (e) {
      return '';
    }
  }

  function getSupportedCodes() {
    var list = window.AlphaI18nLanguages || [];
    return list.map(function (x) { return x.code; });
  }

  function normalize(code) {
    if (!code) return 'ru';
    var v = String(code).trim();
    if (v.toLowerCase() === 'kz') v = 'kk';
    if (v.toLowerCase() === 'zh') v = 'zh-CN';
    var supported = getSupportedCodes();
    if (supported.indexOf(v) !== -1) return v;
    var shortCode = v.split('-')[0].toLowerCase();
    for (var i = 0; i < supported.length; i++) {
      var item = supported[i].toLowerCase();
      if (item === shortCode || item.indexOf(shortCode + '-') === 0) return supported[i];
    }
    return 'ru';
  }

  function detectBrowserLang() {
    var langs = [];
    try {
      if (navigator.languages && navigator.languages.length) langs = navigator.languages.slice();
      else if (navigator.language) langs = [navigator.language];
    } catch (e) {}
    for (var i = 0; i < langs.length; i++) {
      var n = normalize(langs[i]);
      if (n) return n;
    }
    return 'ru';
  }

  function getCurrentLang(defaultLang) {
    var fromStorage = '';
    try { fromStorage = localStorage.getItem(STORAGE_KEY) || ''; } catch (e) {}
    if (fromStorage) return normalize(fromStorage);
    var cookie = getCookie(STORAGE_KEY);
    if (cookie) return normalize(cookie);
    return normalize(defaultLang || detectBrowserLang());
  }

  function persistLang(lang) {
    var value = normalize(lang);
    try { localStorage.setItem(STORAGE_KEY, value); } catch (e) {}
    setCookie(STORAGE_KEY, value);
    document.documentElement.setAttribute('lang', value);
    document.documentElement.setAttribute('data-lang', value);
    return value;
  }

  function baseTextValue(node) {
    if (!node) return '';
    try {
      if (!node.__alphaBaseText && typeof node.nodeValue === 'string') {
        node.__alphaBaseText = node.nodeValue;
      }
      return node.__alphaBaseText || node.nodeValue || '';
    } catch (e) {
      return node.nodeValue || '';
    }
  }

  function baseAttrValue(el, attr) {
    if (!el || !attr) return '';
    var key = 'alphaBase' + attr.replace(/-([a-z])/g, function (_, c) { return c.toUpperCase(); });
    if (!el.dataset[key] && el.getAttribute(attr) !== null) {
      el.dataset[key] = el.getAttribute(attr);
    }
    return el.dataset[key] || el.getAttribute(attr) || '';
  }

  function shouldSkipNode(node) {
    if (!node || !node.parentElement) return true;
    var parentTag = node.parentElement.tagName;
    if (!parentTag) return false;
    return parentTag === 'SCRIPT' || parentTag === 'STYLE' || parentTag === 'NOSCRIPT';
  }

  function translateText(raw) {
    if (!raw || typeof raw !== 'string') return raw;
    var trimmed = raw.trim();
    if (!trimmed) return raw;
    var translated = activePack[trimmed];
    if (!translated) return raw;
    return raw.replace(trimmed, translated);
  }

  function markTextMutation(node) {
    if (!node) return;
    ignoredTextNodes.add(node);
  }

  function shouldIgnoreTextMutation(node) {
    if (!node || !ignoredTextNodes.has(node)) return false;
    ignoredTextNodes.delete(node);
    return true;
  }

  function markAttributeMutation(node, attr) {
    if (!node || !attr) return;
    var current = ignoredAttributeMutations.get(node);
    if (!current) {
      current = Object.create(null);
      ignoredAttributeMutations.set(node, current);
    }
    current[attr] = (current[attr] || 0) + 1;
  }

  function shouldIgnoreAttributeMutation(node, attr) {
    if (!node || !attr) return false;
    var current = ignoredAttributeMutations.get(node);
    if (!current || !current[attr]) return false;
    current[attr] -= 1;
    if (current[attr] <= 0) delete current[attr];
    if (!Object.keys(current).length) ignoredAttributeMutations.delete(node);
    return true;
  }

  function translateElementAttributes(el) {
    if (!el || !el.getAttribute) return;
    ATTRS.forEach(function (attr) {
      var base = baseAttrValue(el, attr);
      if (!base) return;
      var translated = activePack[base];
      markAttributeMutation(el, attr);
      if (translated) {
        el.setAttribute(attr, translated);
      } else {
        el.setAttribute(attr, base);
      }
    });
  }

  function translateElement(el) {
    if (!el) return;
    translateElementAttributes(el);
    if (!el.querySelectorAll) return;
    el.querySelectorAll('*').forEach(function (node) {
      translateElementAttributes(node);
    });
  }

  function translateTree(root) {
    if (!root) return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var node;
    while ((node = walker.nextNode())) {
      if (shouldSkipNode(node)) continue;
      var base = baseTextValue(node);
      if (!base) continue;
      markTextMutation(node);
      node.nodeValue = translateText(base);
    }
    if (root.nodeType === 1) translateElement(root);
  }

  function watchDomTranslations() {
    if (!document.body) return;
    if (observer) observer.disconnect();
    observer = new MutationObserver(function (mutations) {
      mutations.forEach(function (m) {
        if (m.type === 'childList') {
          m.addedNodes.forEach(function (n) {
            if (n.nodeType === 1) translateTree(n);
            if (n.nodeType === 3 && !shouldSkipNode(n)) {
              var base = baseTextValue(n);
              markTextMutation(n);
              n.nodeValue = translateText(base);
            }
          });
          return;
        }

        if (m.type === 'characterData' && m.target && m.target.nodeType === 3 && !shouldSkipNode(m.target)) {
          if (shouldIgnoreTextMutation(m.target)) return;
          m.target.__alphaBaseText = m.target.nodeValue;
          markTextMutation(m.target);
          m.target.nodeValue = translateText(m.target.__alphaBaseText);
          return;
        }

        if (m.type === 'attributes' && m.target && m.target.nodeType === 1 && ATTRS.indexOf(m.attributeName) !== -1) {
          if (shouldIgnoreAttributeMutation(m.target, m.attributeName)) return;
          var attrTarget = m.target;
          var attr = m.attributeName;
          var key = 'alphaBase' + attr.replace(/-([a-z])/g, function (_, c) { return c.toUpperCase(); });
          attrTarget.dataset[key] = attrTarget.getAttribute(attr) || '';
          translateElementAttributes(attrTarget);
        }
      });
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS
    });
  }

  function resolvePack(value, pack) {
    activePack = pack || {};
    return value;
  }

  function fetchPack(value) {
    return fetch('/js/locales/' + value + '.json', { cache: 'force-cache' })
      .then(function (r) { if (!r.ok) throw new Error('pack'); return r.json(); })
      .then(function (pack) {
        packCache[value] = pack || {};
        return packCache[value];
      })
      .catch(function () {
        packCache[value] = {};
        return packCache[value];
      })
      .finally(function () {
        delete pendingPackRequests[value];
      });
  }

  function loadPack(lang) {
    var value = normalize(lang);
    if (packCache[value]) {
      return Promise.resolve(resolvePack(value, packCache[value]));
    }
    if (!pendingPackRequests[value]) {
      pendingPackRequests[value] = fetchPack(value);
    }
    return pendingPackRequests[value].then(function (pack) {
      return resolvePack(value, pack);
    });
  }

  function renderMenuSelection(dropdownRoot, toggleBtn, lang) {
    var list = window.AlphaI18nLanguages || [];
    list.forEach(function (l) {
      if (l.code === lang && toggleBtn) toggleBtn.textContent = l.label;
    });
    dropdownRoot.querySelectorAll('.dropdown-item').forEach(function (item) {
      item.classList.toggle('active', item.getAttribute('data-lang') === lang);
    });
  }

  function ensureGoogleScript(pageLang) {
    if (window.__alphaGoogleTranslateLoaded) return;
    window.__alphaGoogleTranslateLoaded = true;
    if (!document.getElementById('google_translate_element')) {
      var host = document.createElement('div');
      host.id = 'google_translate_element';
      host.style.display = 'none';
      (document.body || document.documentElement).appendChild(host);
    }
    window.alphaGoogleTranslateInit = function () {
      if (!(window.google && window.google.translate && window.google.translate.TranslateElement)) return;
      new window.google.translate.TranslateElement({
        pageLanguage: pageLang || 'ru',
        autoDisplay: false
      }, 'google_translate_element');
    };
    var s = document.createElement('script');
    s.src = 'https://translate.google.com/translate_a/element.js?cb=alphaGoogleTranslateInit';
    s.async = true;
    document.head.appendChild(s);
  }

  function applyGoogleLang(lang) {
    var value = persistLang(lang);
    setCookie(GOOGTRANS_COOKIE, '/auto/' + value);
    window.location.reload();
    return Promise.resolve(value);
  }

  function applyPackageLang(lang, extras) {
    var value = persistLang(lang);
    return loadPack(value).then(function () {
      if (extras) {
        Object.keys(extras).forEach(function (key) {
          activePack[key] = extras[key];
        });
      }
      translateTree(document.body);
      watchDomTranslations();
      return value;
    });
  }

  function buildLanguageMenu(dropdownRoot, toggleBtn, options) {
    if (!dropdownRoot) return;
    var menu = dropdownRoot.querySelector('.dropdown-menu');
    if (!menu) return;

    var list = window.AlphaI18nLanguages || [];
    menu.innerHTML = list.map(function (l) {
      return '<li><a class="dropdown-item" data-lang="' + l.code + '" href="#">' + l.label + '</a></li>';
    }).join('');

    var opts = options || {};
    var newsMode = !!opts.newsMode;
    var detected = getCurrentLang(opts.defaultLang || detectBrowserLang());
    var apply = newsMode ? applyGoogleLang : applyPackageLang;

    renderMenuSelection(dropdownRoot, toggleBtn, detected);
    apply(detected).then(function (finalLang) {
      renderMenuSelection(dropdownRoot, toggleBtn, finalLang || detected);
    }).catch(function () {});

    menu.querySelectorAll('.dropdown-item').forEach(function (item) {
      item.addEventListener('click', function (e) {
        e.preventDefault();
        var target = normalize(item.getAttribute('data-lang'));
        apply(target).then(function (finalLang) {
          renderMenuSelection(dropdownRoot, toggleBtn, finalLang || target);
        }).catch(function () {
          renderMenuSelection(dropdownRoot, toggleBtn, target);
        });
      });
    });
  }

  window.AlphaI18n = {
    normalize: normalize,
    detectBrowserLang: detectBrowserLang,
    getCurrentLang: getCurrentLang,
    persistLang: persistLang,
    ensureGoogleScript: ensureGoogleScript,
    applyGoogleLang: applyGoogleLang,
    applyPackageLang: applyPackageLang,
    buildLanguageMenu: buildLanguageMenu,
    t: translateText
  };
})(window, document);
