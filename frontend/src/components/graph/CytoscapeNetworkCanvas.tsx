import { useEffect, useRef } from "react";
import cytoscape, { type Core } from "cytoscape";
import { Button } from "../ui";
import type { CytoscapeGraphElements, GraphNodeData } from "../../types/graph";

interface CytoscapeNetworkCanvasProps {
  elements: CytoscapeGraphElements;
  selectedNodeId: string | null;
  highlightedNodeIds?: string[];
  onSelectNode: (node: GraphNodeData) => void;
}

export function CytoscapeNetworkCanvas({
  elements,
  selectedNodeId,
  highlightedNodeIds = [],
  onSelectNode,
}: CytoscapeNetworkCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let cy: Core | null = null;
    try {
      cy = cytoscape({
        container,
        elements: [...elements.nodes, ...elements.edges],
        style: [
          {
            selector: "node",
            style: {
              label: "data(label)",
              "font-size": "10px",
              "font-family": "Inter, sans-serif",
              color: "#0f1e3a",
              "text-valign": "bottom",
              "text-margin-y": 6,
              "background-color": "#e2e8f0",
              "border-width": 2,
              "border-color": "#0f1e3a",
              width: 32,
              height: 32,
            },
          },
          {
            selector: 'node[entity_type = "patient"]',
            style: {
              shape: "ellipse",
              "background-color": "#dbeafe",
              "border-color": "#1d4ed8",
            },
          },
          {
            selector: 'node[entity_type = "provider"]',
            style: {
              shape: "hexagon",
              "background-color": "#0f1e3a",
              "border-color": "#c59b27",
              color: "#0f1e3a",
              width: 38,
              height: 38,
            },
          },
          {
            selector: 'node[entity_type = "hospital"]',
            style: {
              shape: "round-rectangle",
              "background-color": "#fef3c7",
              "border-color": "#b45309",
              width: 40,
              height: 34,
            },
          },
          {
            selector: 'node[entity_type = "policy"]',
            style: {
              shape: "round-triangle",
              "background-color": "#e0f2fe",
              "border-color": "#0369a1",
            },
          },
          {
            selector: 'node[entity_type = "claim"]',
            style: {
              shape: "diamond",
              "background-color": "#f1f5f9",
              "border-color": "#475569",
              width: 34,
              height: 34,
            },
          },
          {
            selector: 'node[risk_category = "High"]',
            style: {
              "border-color": "#ea580c",
              "border-width": 3,
            },
          },
          {
            selector: 'node[risk_category = "Critical"]',
            style: {
              "border-color": "#dc2626",
              "border-width": 4,
            },
          },
          {
            selector: "node.highlighted",
            style: {
              "border-color": "#c59b27",
              "border-width": 4,
            },
          },
          {
            selector: "node.selected-node",
            style: {
              "border-color": "#1d4ed8",
              "border-width": 4,
            },
          },
          {
            selector: "edge",
            style: {
              width: 1.8,
              "line-color": "#94a3b8",
              "target-arrow-color": "#94a3b8",
              "curve-style": "bezier",
              label: "data(relationship_type)",
              "font-size": "8px",
              color: "#475569",
              "text-rotation": "autorotate",
              "text-background-color": "#ffffff",
              "text-background-opacity": 0.85,
              "text-background-padding": "2px",
            },
          },
        ],
        layout: {
          name: "cose",
          animate: false,
          padding: 28,
        },
      });

      cy.on("tap", "node", (evt) => {
        const data = evt.target.data() as GraphNodeData;
        onSelectNode(data);
      });

      cyRef.current = cy;
    } catch {
      // Headless / jsdom fallback when canvas rendering is unavailable
      cyRef.current = null;
    }

    return () => {
      if (cy) {
        cy.destroy();
      }
      cyRef.current = null;
    };
  }, [elements, onSelectNode]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.nodes().removeClass("highlighted selected-node");
    for (const nid of highlightedNodeIds) {
      cy.getElementById(nid).addClass("highlighted");
    }
    if (selectedNodeId) {
      cy.getElementById(selectedNodeId).addClass("selected-node");
    }
  }, [highlightedNodeIds, selectedNodeId]);

  const handleZoomIn = () => {
    const cy = cyRef.current;
    if (cy) cy.zoom(cy.zoom() * 1.2);
  };

  const handleZoomOut = () => {
    const cy = cyRef.current;
    if (cy) cy.zoom(cy.zoom() * 0.8);
  };

  const handleFit = () => {
    const cy = cyRef.current;
    if (cy) cy.fit(undefined, 24);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs text-ink-secondary">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-blue-200 border border-blue-700" />
            Patient
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 bg-navy-900 border border-gold-500" />
            Provider
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-sm bg-amber-100 border border-amber-700" />
            Hospital
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rotate-45 bg-slate-100 border border-slate-600" />
            Claim
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-red-600" />
            High/Critical Cluster
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <Button type="button" size="sm" variant="secondary" onClick={handleZoomIn}>
            Zoom +
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={handleZoomOut}>
            Zoom -
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={handleFit}>
            Fit Graph
          </Button>
        </div>
      </div>

      <div
        ref={containerRef}
        aria-label="Interactive fraud network graph"
        data-testid="cytoscape-graph-canvas"
        className="h-[440px] w-full rounded-xl border border-line-subtle bg-white"
      />

      {/* Accessible node list for keyboard/screen-reader selection */}
      <div className="flex flex-wrap gap-1.5 pt-1" aria-label="Graph entities">
        {elements.nodes.slice(0, 18).map((n) => (
          <button
            key={n.data.id}
            type="button"
            onClick={() => onSelectNode(n.data)}
            className={`rounded-md border px-2 py-1 text-xs transition-colors ${
              selectedNodeId === n.data.id
                ? "border-horizon-600 bg-navy-900 text-white"
                : "border-line-subtle bg-surface-muted text-ink-secondary hover:border-navy-900 hover:text-navy-900"
            }`}
          >
            {n.data.entity_type}: {n.data.label}
          </button>
        ))}
      </div>
    </div>
  );
}
