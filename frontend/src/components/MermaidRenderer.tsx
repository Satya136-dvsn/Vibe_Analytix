"use client";

import React, { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';

interface MermaidRendererProps {
  chart: string;
}

export function MermaidRenderer({ chart }: MermaidRendererProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [svgContent, setSvgContent] = useState<string>('');

  useEffect(() => {
    mermaid.initialize({
      startOnLoad: false,
      theme: 'base',
      themeVariables: {
        fontFamily: 'Inter, sans-serif',
        primaryColor: '#ffffff',
        primaryTextColor: '#171717',
        primaryBorderColor: '#e5e5e5',
        lineColor: '#a3a3a3',
        secondaryColor: '#fafafa',
        tertiaryColor: '#f5f5f5',
      },
      flowchart: {
        htmlLabels: true,
        curve: 'basis'
      }
    });

    const renderChart = async () => {
      if (containerRef.current && chart) {
        try {
          const id = `mermaid-${Math.random().toString(36).substr(2, 9)}`;
          const { svg } = await mermaid.render(id, chart);
          setSvgContent(svg);
        } catch (error) {
          console.error('Mermaid rendering failed', error);
          setSvgContent(`<div class="text-red-500 p-4 border border-red-200 rounded bg-red-50 text-sm">Failed to render diagram</div>`);
        }
      }
    };

    renderChart();
  }, [chart]);

  return (
    <div 
      className="w-full overflow-x-auto p-6 bg-white border border-neutral-200 rounded-xl flex justify-center"
      dangerouslySetInnerHTML={{ __html: svgContent }}
    />
  );
}
