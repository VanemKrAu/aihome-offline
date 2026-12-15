(function (global) {
  'use strict';
  if (global.AiHomeEngines) return;

  const ENGINES = [
    {
      key: 'bing',
      label: '必应 Bing',
      shortLabel: '必应',
      icon: 'assets/engines/bing.png',
      searchUrl: 'https://cn.bing.com/search?q=',
    },
    {
      key: 'baidu',
      label: '百度',
      shortLabel: '百度',
      icon: 'assets/engines/baidu.png',
      searchUrl: 'https://www.baidu.com/s?wd=',
    },
    {
      key: 'google',
      label: 'Google',
      shortLabel: 'Google',
      icon: 'assets/engines/google.svg',
      searchUrl: 'https://www.google.com/search?q=',
    },
    {
      key: 'duckduckgo',
      label: 'DuckDuckGo',
      shortLabel: 'DuckDuckGo',
      icon: 'assets/engines/duckduckgo.png',
      searchUrl: 'https://duckduckgo.com/?q=',
    },
    {
      key: 'zhihu',
      label: '知乎',
      shortLabel: '知乎',
      icon: 'assets/engines/zhihu.svg',
      searchUrl: 'https://www.zhihu.com/search?type=content&q=',
    },
    {
      key: 'xiaohongshu',
      label: '小红书',
      shortLabel: '小红书',
      icon: 'assets/engines/xiaohongshu.svg',
      searchUrl: 'https://www.xiaohongshu.com/search_result?keyword=',
    },
    {
      key: 'github',
      label: 'GitHub',
      shortLabel: 'GitHub',
      icon: 'assets/engines/github.svg',
      searchUrl: 'https://github.com/search?q=',
    },
    {
      key: 'bilibili',
      label: '哔哩哔哩',
      shortLabel: 'Bilibili',
      icon: 'assets/engines/bilibili.svg',
      searchUrl: 'https://search.bilibili.com/all?keyword=',
    },
  ];

  const DEFAULT_ENGINE_KEY = 'bing';

  function getEngine(key) {
    return ENGINES.find((engine) => engine.key === key) || ENGINES[0];
  }

  global.AiHomeEngines = { ENGINES, DEFAULT_ENGINE_KEY, getEngine };
})(typeof globalThis !== 'undefined' ? globalThis : window);
