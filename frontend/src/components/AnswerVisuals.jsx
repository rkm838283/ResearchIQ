import { useId } from "react";
import ProtectedImage from "./ProtectedImage";

function wrapLabel(label, maxLength = 62) {
  const words = label.split(/\s+/);
  const lines = [];
  let line = "";

  words.forEach((word) => {
    const candidate = line ? `${line} ${word}` : word;
    if (candidate.length > maxLength && line) {
      lines.push(line);
      line = word;
    } else {
      line = candidate;
    }
  });
  if (line) lines.push(line);
  return lines.slice(0, 2);
}

export default function AnswerVisuals({ figures = [], tables = [], chart, diagram, notice }) {
  const markerId = `diagram-arrow-${useId().replace(/:/g, "")}`;
  if (!figures.length && !tables.length && !chart && !diagram && !notice) return null;

  const nodeX = 52;
  const nodeWidth = 636;
  const nodeHeight = 78;
  const verticalGap = 48;
  const positions = new Map(
    (diagram?.nodes || []).map((node, index) => [
      node.id,
      { x: nodeX, y: 18 + index * (nodeHeight + verticalGap) },
    ])
  );
  const svgHeight = diagram
    ? 36 + diagram.nodes.length * (nodeHeight + verticalGap) - verticalGap
    : 0;

  return (
    <div className="answer-visuals">
      {figures.length > 0 && (
        <div className="answer-figures">
          <strong className="visual-heading">Related paper figures</strong>
          {figures.map((figure, index) => (
            <figure className="answer-figure" key={`${figure.paper_id}-${figure.page}-${index}`}>
              <ProtectedImage src={figure.url} alt={figure.caption || `Figure from ${figure.title}`} />
              <figcaption>
                <strong>{figure.caption || figure.title}</strong>
                <span>Page {figure.page}</span>
              </figcaption>
            </figure>
          ))}
        </div>
      )}
      {tables.length > 0 && (
        <div className="answer-tables">
          <strong className="visual-heading">Requested paper tables</strong>
          {tables.map((table, tableIndex) => (
            <div className="extracted-table" key={`${table.paper_id}-${table.index}-${tableIndex}`}>
              <strong>{table.title} · Page {table.page}</strong>
              <div className="table-scroll">
                <table>
                  <tbody>
                    {table.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, cellIndex) => (
                          rowIndex === 0
                            ? <th key={cellIndex}>{cell}</th>
                            : <td key={cellIndex}>{cell}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}
      {chart && (
        <div className="answer-chart">
          <strong className="visual-heading">Generated from paper data · {chart.title}</strong>
          <svg
            viewBox="0 0 720 360"
            role="img"
            aria-label={`${chart.type === "line" ? "Line" : "Bar"} chart: ${chart.title}`}
          >
            {(() => {
              const values = chart.values;
              const labels = chart.labels;
              const top = 36;
              const plotHeight = 220;
              const min = Math.min(0, ...values);
              const max = Math.max(0, ...values);
              const range = max - min || 1;
              const baseline = top + (max / range) * plotHeight;
              const slotWidth = 620 / values.length;
              const points = values.map((value, index) => ({
                x: 58 + index * slotWidth + slotWidth / 2,
                y: top + ((max - value) / range) * plotHeight,
              }));
              return (
                <g>
                  <line x1="48" y1={baseline} x2="690" y2={baseline} stroke="#bfc2d0" />
                  {chart.type === "line" && (
                    <polyline
                      points={points.map((point) => `${point.x},${point.y}`).join(" ")}
                      fill="none"
                      stroke="#8376e8"
                      strokeWidth="3"
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                  )}
                  {values.map((value, index) => {
                    const height = Math.abs(value) / range * plotHeight;
                    const x = 58 + index * slotWidth + (slotWidth - Math.min(42, slotWidth * 0.58)) / 2;
                    const y = value >= 0 ? baseline - height : baseline;
                    const label = String(labels[index] || `Item ${index + 1}`);
                    return (
                      <g key={`${label}-${index}`}>
                        <title>{`${label}: ${value}`}</title>
                        {chart.type === "line"
                          ? <circle cx={points[index].x} cy={points[index].y} r="5" fill="#8376e8" />
                          : <rect
                            x={x}
                            y={y}
                            width={Math.min(42, slotWidth * 0.58)}
                            height={Math.max(height, 1)}
                            rx="4"
                            fill="#8376e8"
                          />}
                        <text x={points[index].x} y={chart.type === "line" ? points[index].y - 9 : value >= 0 ? y - 7 : y + height + 15}
                          textAnchor="middle" fill="#565d70" fontSize="11">
                          {value}
                        </text>
                        <text x={points[index].x} y="292"
                          textAnchor="middle" fill="#687086" fontSize="10">
                          <title>{label}</title>
                          {label.length > 14 ? `${label.slice(0, 13)}…` : label}
                        </text>
                      </g>
                    );
                  })}
                </g>
              );
            })()}
          </svg>
        </div>
      )}
      {diagram && (
        <div className="answer-diagram">
          <strong className="visual-heading">Generated diagram · {diagram.title}</strong>
          <svg
            viewBox={`0 0 740 ${svgHeight}`}
            role="img"
            aria-label={`Generated diagram: ${diagram.title}`}
          >
            <defs>
              <marker id={markerId} markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
                <path d="M0,0 L8,4 L0,8 z" fill="#8478df" />
              </marker>
            </defs>
            {diagram.edges.map((edge, index) => {
              const from = positions.get(edge.from);
              const to = positions.get(edge.to);
              if (!from || !to) return null;
              const startY = from.y + nodeHeight;
              const endY = to.y;
              return (
                <path
                  key={`${edge.from}-${edge.to}-${index}`}
                  d={`M 370 ${startY} C 370 ${startY + 20}, 370 ${endY - 20}, 370 ${endY}`}
                  fill="none"
                  stroke="#8478df"
                  strokeWidth="2"
                  markerEnd={`url(#${markerId})`}
                />
              );
            })}
            {diagram.nodes.map((node) => {
              const position = positions.get(node.id);
              const lines = wrapLabel(node.label);
              return (
                <g key={node.id}>
                  <rect
                    x={position.x}
                    y={position.y}
                    width={nodeWidth}
                    height={nodeHeight}
                    rx="12"
                    fill="#f7f6ff"
                    stroke="#dcd8f7"
                    strokeWidth="1.5"
                  />
                  <text
                    x="370"
                    y={position.y + (lines.length > 1 ? 34 : 45)}
                    textAnchor="middle"
                    fill="#38354f"
                    fontSize="16"
                    fontFamily="DM Sans, sans-serif"
                  >
                    {lines.map((line, index) => (
                      <tspan key={index} x="370" dy={index === 0 ? 0 : 21}>{line}</tspan>
                    ))}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}
      {notice && <p className="visual-notice">{notice}</p>}
    </div>
  );
}
