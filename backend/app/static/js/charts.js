/**
 * SecureExam — Motor ligero de gráficas SVG en JavaScript puro
 */
(function (global) {
  'use strict';

  function createSvgEl(tag, attrs) {
    var el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.keys(attrs || {}).forEach(function (key) {
      el.setAttribute(key, String(attrs[key]));
    });
    return el;
  }

  function renderAreaChart(containerId, labels, values, unitSuffix) {
    var container = document.getElementById(containerId);
    if (!container || !values.length) return;

    container.innerHTML = '';
    var width = 640;
    var height = 220;
    var padL = 38;
    var padR = 16;
    var padT = 18;
    var padB = 34;
    var innerW = width - padL - padR;
    var innerH = height - padT - padB;
    var maxVal = Math.max.apply(null, values) * 1.15 || 100;

    var svg = createSvgEl('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      style: 'width: 100%; height: auto; display: block;',
      role: 'img',
      'aria-label': 'Gráfica de tendencia temporal'
    });

    var defs = createSvgEl('defs', {});
    var grad = createSvgEl('linearGradient', { id: containerId + '-grad', x1: '0', y1: '0', x2: '0', y2: '1' });
    grad.appendChild(createSvgEl('stop', { offset: '0%', 'stop-color': '#2563EB', 'stop-opacity': '0.22' }));
    grad.appendChild(createSvgEl('stop', { offset: '100%', 'stop-color': '#2563EB', 'stop-opacity': '0.0' }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    // Horizontal grid lines
    for (var g = 0; g <= 4; g++) {
      var gy = padT + (innerH / 4) * g;
      var tickVal = Math.round(maxVal - (maxVal / 4) * g);
      svg.appendChild(createSvgEl('line', {
        x1: padL, y1: gy, x2: width - padR, y2: gy,
        stroke: '#E2E8F0', 'stroke-width': '1'
      }));
      var yLabel = createSvgEl('text', {
        x: padL - 8, y: gy + 4,
        'text-anchor': 'end', fill: '#64748B',
        'font-size': '11', 'font-family': 'IBM Plex Mono, monospace'
      });
      yLabel.textContent = String(tickVal);
      svg.appendChild(yLabel);
    }

    var points = values.map(function (val, idx) {
      var x = padL + (innerW / Math.max(values.length - 1, 1)) * idx;
      var y = padT + innerH - (val / maxVal) * innerH;
      return { x: x, y: y, val: val, label: labels[idx] };
    });

    var linePath = points.map(function (p, i) {
      return (i === 0 ? 'M' : 'L') + p.x.toFixed(1) + ' ' + p.y.toFixed(1);
    }).join(' ');

    var areaPath = linePath + ' L' + points[points.length - 1].x.toFixed(1) + ' ' + (padT + innerH) +
      ' L' + points[0].x.toFixed(1) + ' ' + (padT + innerH) + ' Z';

    svg.appendChild(createSvgEl('path', { d: areaPath, fill: 'url(#' + containerId + '-grad)' }));
    svg.appendChild(createSvgEl('path', {
      d: linePath, fill: 'none', stroke: '#2563EB',
      'stroke-width': '2.5', 'stroke-linecap': 'round', 'stroke-linejoin': 'round'
    }));

    var tooltip = document.createElement('div');
    tooltip.className = 'chart-tooltip font-mono';
    container.appendChild(svg);
    container.appendChild(tooltip);

    points.forEach(function (pt) {
      var xLabel = createSvgEl('text', {
        x: pt.x, y: height - 10,
        'text-anchor': 'middle', fill: '#64748B',
        'font-size': '11', 'font-family': 'DM Sans, sans-serif'
      });
      xLabel.textContent = pt.label;
      svg.appendChild(xLabel);

      var dot = createSvgEl('circle', {
        cx: pt.x, cy: pt.y, r: '4.5',
        fill: '#FFFFFF', stroke: '#2563EB', 'stroke-width': '2.5',
        style: 'cursor: pointer;'
      });

      dot.addEventListener('mouseenter', function () {
        dot.setAttribute('r', '6');
        dot.setAttribute('fill', '#6D28D9');
        tooltip.textContent = pt.label + ': ' + pt.val + (unitSuffix || '');
        tooltip.style.left = Math.min(82, (pt.x / width) * 100) + '%';
        tooltip.style.top = Math.max(4, (pt.y / height) * 100 - 16) + '%';
        tooltip.classList.add('is-visible');
      });

      dot.addEventListener('mouseleave', function () {
        dot.setAttribute('r', '4.5');
        dot.setAttribute('fill', '#FFFFFF');
        tooltip.classList.remove('is-visible');
      });

      svg.appendChild(dot);
    });
  }

  function renderBarChart(containerId, labels, values, barColor) {
    var container = document.getElementById(containerId);
    if (!container || !values.length) return;

    container.innerHTML = '';
    var width = 520;
    var height = 210;
    var padL = 36;
    var padR = 12;
    var padT = 16;
    var padB = 34;
    var innerW = width - padL - padR;
    var innerH = height - padT - padB;
    var maxVal = Math.max.apply(null, values) * 1.15 || 100;

    var svg = createSvgEl('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      style: 'width: 100%; height: auto; display: block;',
      role: 'img',
      'aria-label': 'Gráfica de distribución de calificaciones'
    });

    for (var g = 0; g <= 3; g++) {
      var gy = padT + (innerH / 3) * g;
      svg.appendChild(createSvgEl('line', {
        x1: padL, y1: gy, x2: width - padR, y2: gy,
        stroke: '#E2E8F0', 'stroke-width': '1'
      }));
      var yText = createSvgEl('text', {
        x: padL - 8, y: gy + 4,
        'text-anchor': 'end', fill: '#64748B',
        'font-size': '11', 'font-family': 'IBM Plex Mono, monospace'
      });
      yText.textContent = String(Math.round(maxVal - (maxVal / 3) * g));
      svg.appendChild(yText);
    }

    var slotW = innerW / values.length;
    var barW = Math.min(44, slotW * 0.56);

    values.forEach(function (val, idx) {
      var bh = (val / maxVal) * innerH;
      var bx = padL + slotW * idx + (slotW - barW) / 2;
      var by = padT + innerH - bh;

      var rect = createSvgEl('rect', {
        x: bx, y: by, width: barW, height: Math.max(4, bh),
        rx: '5', fill: idx === values.length - 1 ? '#6D28D9' : (barColor || '#2563EB')
      });
      svg.appendChild(rect);

      var valText = createSvgEl('text', {
        x: bx + barW / 2, y: by - 6,
        'text-anchor': 'middle', fill: '#0F172A',
        'font-size': '11', 'font-weight': '600', 'font-family': 'IBM Plex Mono, monospace'
      });
      valText.textContent = String(val);
      svg.appendChild(valText);

      var xLabel = createSvgEl('text', {
        x: bx + barW / 2, y: height - 10,
        'text-anchor': 'middle', fill: '#64748B',
        'font-size': '11', 'font-family': 'DM Sans, sans-serif'
      });
      xLabel.textContent = labels[idx];
      svg.appendChild(xLabel);
    });

    container.appendChild(svg);
  }

  global.SecureExamCharts = {
    renderAreaChart: renderAreaChart,
    renderBarChart: renderBarChart
  };
})(window);
