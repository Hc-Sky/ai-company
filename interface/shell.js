/* Éléments communs du portail : icônes en SVG et raccourci de recherche. */
(()=>{
  'use strict';
  const paths={
    home:'M3 11.5 12 4l9 7.5M5.5 10v9.5h5v-5.5h3v5.5h5V10',
    board:'M4 5h4.5v14H4zM9.75 5h4.5v9h-4.5zM15.5 5H20v11.5h-4.5z',
    library:'M5 4.5h3.5v15H5zM10 4.5h3.5v15H10zM15.3 5.2l3.3-.9 3.4 14.6-3.3.8z',
    people:'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.4-3.8 3-6 6.5-6s6.100 2.200 6.500 6M16 4.300a3.500 3.500 0 0 1 0 6.400M18 14.500c2 .8 3.300 2.700 3.500 5.500',
    search:'M10.500 18a7.500 7.500 0 1 0 0-15 7.500 7.500 0 0 0 0 15zM16 16l5 5',
    plus:'M12 5v14M5 12h14',
    check:'M5 12.500 10 17.500 19.500 7',
    alert:'M12 7v6.500M12 17v.2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z',
    bolt:'M13 3 5 13.500h6L10.500 21 19 10h-6z',
    doc:'M6.500 3h7.500l4 4v14h-11.500zM14 3v4.500h4',
    clip:'M20 11.500 12 19.500a4.700 4.700 0 0 1-6.700-6.700l8.500-8.500a3.100 3.100 0 0 1 4.400 4.400l-8.300 8.300a1.500 1.500 0 0 1-2.200-2.200l7.500-7.500',
    send:'M12 19V5M6 11l6-6 6 6',
    chart:'M4 20V10M10 20V4M16 20v-7M21 20H3',
    scale:'M12 4v16M7.500 20h9M5 7h14M5 7l-2.500 6.500a3 3 0 0 0 5 0zM19 7l-2.500 6.500a3 3 0 0 0 5 0z',
    pen:'M4 20l1-4.500L16 4.500a2.100 2.100 0 0 1 3 3L8 18.500zM14 6.500l3 3',
    slides:'M3.500 5h17v11h-17zM12 16v4M8 20h8',
    code:'M8.500 7 3.500 12l5 5M15.500 7l5 5-5 5M13.500 5l-3 14',
    link:'M9.500 14.500 14.500 9.500M11 6.500l1.500-1.500a4.200 4.200 0 0 1 6 6L17 12.500M13 17.500 11.500 19a4.200 4.200 0 0 1-6-6L7 11.500',
    idea:'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.500 10.900c.6.500 1 1.200 1 2.100h5c0-.9.4-1.600 1-2.100A6 6 0 0 0 12 3z',
    moon:'M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500z',
    circle:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z',
    target:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 11.500v1',
    chevron:'M9 5l7 7-7 7',
    list:'M8.500 6H20M8.500 12H20M8.500 18H20M4 6h.2M4 12h.2M4 18h.2',
  };
  function icon(name){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('class','icon');svg.setAttribute('aria-hidden','true');
    const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',paths[name]||paths.circle);svg.append(path);
    return svg;
  }
  function fill(root=document){for(const node of root.querySelectorAll('[data-icon]:empty'))node.append(icon(node.dataset.icon));}
  window.atelierIcon=icon;window.atelierIcons=fill;
  fill();
  // La recherche vit sur l'accueil : le raccourci y mène depuis les autres pages.
  if(!document.querySelector('#command-menu'))document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'&&!document.querySelector('#library-search')){e.preventDefault();location.href='/atelier?recherche=1';}});
})();
