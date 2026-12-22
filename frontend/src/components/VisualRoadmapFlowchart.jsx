import React from "react";

const GAP_COLORS = {
  Beginner: { bg: "#fef2f2", border: "#fca5a5", text: "#b91c1c" },
  Intermediate: { bg: "#eff6ff", border: "#93c5fd", text: "#1d4ed8" },
  Advanced: { bg: "#ecfdf5", border: "#6ee7b7", text: "#047857" },
};

const STATUS_STYLE = {
  not_started: { label: "Not Started", bg: "#f1f5f9", border: "#cbd5e1", text: "#475569", cardBorder: "#cbd5e1" },
  in_progress: { label: "In Progress", bg: "#fffbeb", border: "#fcd34d", text: "#b45309", cardBorder: "#f59e0b" },
  completed: { label: "Completed", bg: "#ecfdf5", border: "#6ee7b7", text: "#047857", cardBorder: "#10b981" },
};

/** Word-wrap text into complete multi-line chunks with zero truncation. */
function wrapTextLines(text, maxCharsPerLine = 62) {
  if (!text || !text.trim()) return [];
  const words = text.trim().split(/\s+/);
  const lines = [];
  let current = "";
  for (const word of words) {
    if (!current) {
      current = word;
    } else if (current.length + 1 + word.length <= maxCharsPerLine) {
      current += ` ${word}`;
    } else {
      lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  return lines;
}

/** Estimate pill badge width from label text so uppercase/bold badges never clip. */
function calcPillWidth(label, charWidth = 7.4, padX = 28) {
  return Math.max(76, Math.ceil(label.length * charWidth + padX));
}

export default function VisualRoadmapFlowchart({ roadmap, svgRef, containerRef }) {
  const items = roadmap?.items || [];
  const verifiedSkills = roadmap?.starting_verified_skills || [];

  // Geometry with 120px open center spine gutter (x=520..640)
  const svgWidth = 1160;
  const centerX = svgWidth / 2; // 580
  const leftColX = 40;
  const stageW = 480; // right edge = 520
  const rightColX = 640; // left edge = 640

  const milestoneW = 440;
  const rowGap = 36;

  // Starting point node: wrap verified skill chips across rows (4 per row)
  const startNodeW = 860;
  const startChipsPerRow = 4;
  const chipRows = verifiedSkills.length > 0 ? Math.ceil(verifiedSkills.length / startChipsPerRow) : 0;
  const startNodeH = verifiedSkills.length > 0 ? 58 + chipRows * 54 + 12 : 94;
  const startY = 92;

  let cursorY = startY + startNodeH + 46;
  const stageNodes = [];
  const milestoneNodes = [];
  const stageBySkill = {};

  items.forEach((item, idx) => {
    const isLeft = idx % 2 === 0;
    const x = isLeft ? leftColX : rightColX;
    const y = cursorY;

    const prereqText = item.prerequisites?.length
      ? `Prerequisites: ${item.prerequisites.join(", ")}`
      : "";
    const prereqLines = prereqText ? wrapTextLines(prereqText, 58) : [];
    const summaryLines = wrapTextLines(item.action_summary || "", 62);

    // Compute dynamic height from wrapped content
    const stageH = 78 + prereqLines.length * 16 + summaryLines.length * 16 + 44;

    const hasImportantMilestone =
      item.milestone_project && (idx === 0 || item.priority >= 25 || idx === items.length - 1 || idx % 2 === 1);

    let milestoneLines = [];
    let milestoneH = 0;
    if (hasImportantMilestone) {
      milestoneLines = wrapTextLines(item.milestone_project, 58);
      milestoneH = 48 + milestoneLines.length * 17 + 16;
    }

    const rowHeight = Math.max(stageH, milestoneH);

    const node = {
      ...item,
      isLeft,
      x,
      y,
      w: stageW,
      h: stageH,
      prereqLines,
      summaryLines,
      cx: x + stageW / 2,
      cy: y + stageH / 2,
      innerX: isLeft ? x + stageW : x,
    };
    stageNodes.push(node);
    stageBySkill[item.skill_name] = node;

    if (hasImportantMilestone) {
      const mX = isLeft ? rightColX + 20 : leftColX + 20;
      const mY = y + Math.max(0, Math.round((rowHeight - milestoneH) / 2));
      milestoneNodes.push({
        stageOrder: item.stage_order,
        skillName: item.skill_name,
        lines: milestoneLines,
        fromNode: node,
        isLeftOpposite: isLeft,
        x: mX,
        y: mY,
        w: milestoneW,
        h: milestoneH,
        innerX: isLeft ? mX : mX + milestoneW,
      });
    }

    cursorY += rowHeight + rowGap;
  });

  // Final Destination node with dynamic wrapping and fit-content badge width
  const destW = 780;
  const destSubtitle = `Current Compatibility: ${roadmap.target_match_score ?? "—"}% · Retake skill assessments as you finish milestones to unlock readiness.`;
  const destSubLines = wrapTextLines(destSubtitle, 92);
  const destH = 88 + destSubLines.length * 17 + 16;
  const destX = centerX - destW / 2;
  const destY = cursorY + 14;
  const svgHeight = destY + destH + 46;

  const prereqEdges = [];
  stageNodes.forEach((node) => {
    const matchedPrereqs = (node.prerequisites || []).filter((p) => stageBySkill[p]);
    matchedPrereqs.forEach((pName) => {
      prereqEdges.push({ from: stageBySkill[pName], to: node });
    });
  });

  const startPillLabel = "STARTING POINT · VERIFIED SKILLS";
  const startPillW = calcPillWidth(startPillLabel, 8.5, 32);

  const destPillLabel = "FINAL DESTINATION · TARGET ROLE";
  const destPillW = calcPillWidth(destPillLabel, 8.8, 34);

  return (
    <div
      ref={containerRef}
      className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm overflow-x-auto"
    >
      <svg
        ref={svgRef}
        width={svgWidth}
        height={svgHeight}
        viewBox={`0 0 ${svgWidth} ${svgHeight}`}
        className="w-full h-auto mx-auto block rounded-xl bg-slate-50"
        style={{ fontFamily: "Inter, system-ui, -apple-system, sans-serif" }}
      >
        <defs>
          <marker id="arrowIndigo" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">
            <path d="M0,0 L0,6 L9,3 z" fill="#6366f1" />
          </marker>
          <marker id="arrowAmber" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">
            <path d="M0,0 L0,6 L9,3 z" fill="#f59e0b" />
          </marker>
          <marker id="arrowEmerald" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">
            <path d="M0,0 L0,6 L9,3 z" fill="#10b981" />
          </marker>
          <linearGradient id="headerGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#312e81" />
            <stop offset="100%" stopColor="#4f46e5" />
          </linearGradient>
        </defs>

        {/* Background */}
        <rect x="0" y="0" width={svgWidth} height={svgHeight} fill="#f8fafc" />

        {/* Subtle Center Spine Guide */}
        {stageNodes.length > 0 && (
          <line
            x1={centerX}
            y1={startY + startNodeH}
            x2={centerX}
            y2={destY}
            stroke="#e2e8f0"
            strokeWidth="2"
            strokeDasharray="6,6"
          />
        )}

        {/* Header Banner */}
        <rect x="24" y="16" width={svgWidth - 48} height="56" rx="14" fill="url(#headerGrad)" />
        <text x="44" y="42" fill="#ffffff" fontSize="18" fontWeight="700">
          SkillPath AI — Personalized Visual Roadmap: {roadmap.target_job_title}
        </text>
        <text x="44" y="60" fill="#c7d2fe" fontSize="12">
          Profile v{roadmap.profile_version} · {items.filter((i) => i.status === "completed").length}/{items.length} Completed · Prerequisite-Ordered Learning Flowchart
        </text>

        {/* Legend inside header right */}
        <rect x={svgWidth - 360} y="25" width="320" height="38" rx="9" fill="rgba(255,255,255,0.12)" />
        <circle cx={svgWidth - 340} cy="44" r="5" fill="#94a3b8" />
        <text x={svgWidth - 330} y="48" fill="#e2e8f0" fontSize="11">Not Started</text>
        <circle cx={svgWidth - 248} cy="44" r="5" fill="#f59e0b" />
        <text x={svgWidth - 238} y="48" fill="#e2e8f0" fontSize="11">In Progress</text>
        <circle cx={svgWidth - 156} cy="44" r="5" fill="#10b981" />
        <text x={svgWidth - 146} y="48" fill="#e2e8f0" fontSize="11">Completed</text>

        {/* Starting Point Node */}
        <rect
          x={centerX - startNodeW / 2}
          y={startY}
          width={startNodeW}
          height={startNodeH}
          rx="16"
          fill="#ffffff"
          stroke="#10b981"
          strokeWidth="2.5"
        />
        <rect x={centerX - startNodeW / 2 + 16} y={startY + 12} width={startPillW} height="22" rx="11" fill="#ecfdf5" />
        <text x={centerX - startNodeW / 2 + 16 + startPillW / 2} y={startY + 27} textAnchor="middle" fill="#047857" fontSize="11" fontWeight="700">
          {startPillLabel}
        </text>
        {verifiedSkills.length > 0 ? (
          <>
            <text x={centerX - startNodeW / 2 + 28 + startPillW} y={startY + 27} fill="#475569" fontSize="12">
              Verified baseline competencies ready for your journey:
            </text>
            {verifiedSkills.map((sk, i) => {
              const row = Math.floor(i / startChipsPerRow);
              const col = i % startChipsPerRow;
              const px = centerX - startNodeW / 2 + 16 + col * 208;
              const py = startY + 50 + row * 54;
              return (
                <g key={sk.skill_name}>
                  <rect x={px} y={py} width="198" height="44" rx="10" fill="#f0fdf4" stroke="#bbf7d0" />
                  <text x={px + 10} y={py + 19} fill="#0f172a" fontSize="11" fontWeight="700">
                    {sk.skill_name}
                  </text>
                  <text x={px + 10} y={py + 35} fill="#047857" fontSize="11" fontWeight="600">
                    Verified: {sk.final_score}/100
                  </text>
                </g>
              );
            })}
          </>
        ) : (
          <text x={centerX - startNodeW / 2 + 16} y={startY + 62} fill="#475569" fontSize="13">
            No test-verified skills yet — take a baseline skill assessment to establish your verified starting anchors.
          </text>
        )}

        {/* Connectors Layer (strictly routed inside center spine x=520..640) */}
        {stageNodes.length > 0 && (
          <path
            d={`M ${centerX} ${startY + startNodeH} L ${centerX} ${stageNodes[0].y + 28} L ${stageNodes[0].innerX + (stageNodes[0].isLeft ? 4 : -4)} ${stageNodes[0].y + 28}`}
            fill="none"
            stroke="#6366f1"
            strokeWidth="2.5"
            markerEnd="url(#arrowIndigo)"
          />
        )}

        {stageNodes.map((node, i) => {
          if (i === stageNodes.length - 1) return null;
          const next = stageNodes[i + 1];
          const startX = node.innerX;
          const startYPos = node.y + node.h - 26;
          const endX = next.innerX + (next.isLeft ? 4 : -4);
          const endYPos = next.y + 32;
          return (
            <path
              key={`seq-${node.item_id}`}
              d={`M ${startX} ${startYPos} L ${centerX} ${startYPos} L ${centerX} ${endYPos} L ${endX} ${endYPos}`}
              fill="none"
              stroke="#6366f1"
              strokeWidth="2.2"
              strokeLinejoin="round"
              markerEnd="url(#arrowIndigo)"
            />
          );
        })}

        {prereqEdges.map((edge, idx) => {
          const offset = (idx % 3 - 1) * 14;
          const railX = centerX + offset;
          const sy = edge.from.y + edge.from.h - 14;
          const ey = edge.to.y + 18;
          const ex = edge.to.innerX + (edge.to.isLeft ? 4 : -4);
          return (
            <path
              key={`pre-${idx}`}
              d={`M ${edge.from.innerX} ${sy} L ${railX} ${sy} L ${railX} ${ey} L ${ex} ${ey}`}
              fill="none"
              stroke="#f59e0b"
              strokeWidth="1.7"
              strokeDasharray="5,4"
              strokeLinejoin="round"
              markerEnd="url(#arrowAmber)"
            />
          );
        })}

        {milestoneNodes.map((m) => {
          const x1 = m.fromNode.innerX;
          const y1 = m.fromNode.y + Math.min(54, Math.round(m.fromNode.h / 2));
          const y2 = m.y + Math.round(m.h / 2);
          const x2 = m.innerX + (m.isLeftOpposite ? -4 : 4);
          const elbowX = m.isLeftOpposite ? centerX + 26 : centerX - 26;
          return (
            <path
              key={`mline-${m.stageOrder}`}
              d={`M ${x1} ${y1} L ${elbowX} ${y1} L ${elbowX} ${y2} L ${x2} ${y2}`}
              fill="none"
              stroke="#f59e0b"
              strokeWidth="2"
              strokeDasharray="4,3"
              strokeLinejoin="round"
              markerEnd="url(#arrowAmber)"
            />
          );
        })}

        {stageNodes.length > 0 && (
          <path
            d={`M ${stageNodes[stageNodes.length - 1].innerX} ${stageNodes[stageNodes.length - 1].y + stageNodes[stageNodes.length - 1].h - 24} L ${centerX} ${stageNodes[stageNodes.length - 1].y + stageNodes[stageNodes.length - 1].h - 24} L ${centerX} ${destY - 4}`}
            fill="none"
            stroke="#10b981"
            strokeWidth="2.8"
            strokeLinejoin="round"
            markerEnd="url(#arrowEmerald)"
          />
        )}

        {/* Learning Stage Nodes (Dynamic Multi-Line Wrapping, Zero Truncation) */}
        {stageNodes.map((node) => {
          const st = STATUS_STYLE[node.status] || STATUS_STYLE.not_started;
          const gapBadge = GAP_COLORS[node.gap_level] || GAP_COLORS.Intermediate;
          const pct =
            node.status === "completed"
              ? 100
              : node.required_score > 0
              ? Math.min(100, Math.round((node.current_score / node.required_score) * 100))
              : 100;

          const stagePillLabel = `Stage ${node.stage_order}`;
          const stagePillW = calcPillWidth(stagePillLabel, 7.2, 24);
          const gapPillLabel = `Gap: ${node.gap_level}`;
          const gapPillW = calcPillWidth(gapPillLabel, 7.0, 22);
          const statusPillW = calcPillWidth(st.label, 7.0, 24);

          let lineY = node.y + 74;
          const progressBarY = node.y + node.h - 28;

          return (
            <g key={node.item_id}>
              <rect
                x={node.x}
                y={node.y}
                width={node.w}
                height={node.h}
                rx="14"
                fill="#ffffff"
                stroke={st.cardBorder}
                strokeWidth="2.2"
              />
              {/* Stage Pill */}
              <rect x={node.x + 14} y={node.y + 12} width={stagePillW} height="22" rx="11" fill="#4f46e5" />
              <text x={node.x + 14 + stagePillW / 2} y={node.y + 27} textAnchor="middle" fill="#ffffff" fontSize="11" fontWeight="700">
                {stagePillLabel}
              </text>

              {/* Gap Level Pill */}
              <rect
                x={node.x + 20 + stagePillW}
                y={node.y + 12}
                width={gapPillW}
                height="22"
                rx="11"
                fill={gapBadge.bg}
                stroke={gapBadge.border}
              />
              <text x={node.x + 20 + stagePillW + gapPillW / 2} y={node.y + 27} textAnchor="middle" fill={gapBadge.text} fontSize="10.5" fontWeight="700">
                {gapPillLabel}
              </text>

              {/* Status Pill */}
              <rect
                x={node.x + node.w - 14 - statusPillW}
                y={node.y + 12}
                width={statusPillW}
                height="22"
                rx="11"
                fill={st.bg}
                stroke={st.border}
              />
              <text x={node.x + node.w - 14 - statusPillW / 2} y={node.y + 27} textAnchor="middle" fill={st.text} fontSize="10.5" fontWeight="700">
                {st.label}
              </text>

              {/* Skill Title & Category */}
              <text x={node.x + 14} y={node.y + 56} fill="#0f172a" fontSize="15.5" fontWeight="700">
                {node.skill_name}
              </text>
              <text x={node.x + 14 + calcPillWidth(node.skill_name, 8.6, 12)} y={node.y + 56} fill="#64748b" fontSize="11">
                · {node.category}
              </text>

              {/* Wrapped Prerequisites */}
              {node.prereqLines.map((ln, idx) => {
                const cy = lineY;
                lineY += 16;
                return (
                  <text key={`pr-${idx}`} x={node.x + 14} y={cy} fill="#92400e" fontSize="10.5" fontWeight="600">
                    {ln}
                  </text>
                );
              })}

              {/* Wrapped Action Summary */}
              {node.summaryLines.map((ln, idx) => {
                const cy = lineY;
                lineY += 16;
                return (
                  <text key={`sum-${idx}`} x={node.x + 14} y={cy} fill="#475569" fontSize="11">
                    {ln}
                  </text>
                );
              })}

              {/* Progress Bar */}
              <rect x={node.x + 14} y={progressBarY} width={node.w - 154} height="10" rx="5" fill="#e2e8f0" />
              <rect
                x={node.x + 14}
                y={progressBarY}
                width={Math.max(4, Math.round(((node.w - 154) * pct) / 100))}
                height="10"
                rx="5"
                fill={node.status === "completed" ? "#10b981" : "#6366f1"}
              />
              <text x={node.x + node.w - 130} y={progressBarY + 9} fill="#334155" fontSize="11" fontWeight="700">
                {node.current_score}/{node.required_score} (Gap {node.gap_score})
              </text>
            </g>
          );
        })}

        {/* Milestone Project Nodes (Dynamic Multi-Line Wrapping) */}
        {milestoneNodes.map((m) => {
          const mLabel = `MILESTONE PROJECT · STAGE ${m.stageOrder}`;
          const mPillW = calcPillWidth(mLabel, 8.2, 28);
          return (
            <g key={`m-${m.stageOrder}`}>
              <rect
                x={m.x}
                y={m.y}
                width={m.w}
                height={m.h}
                rx="13"
                fill="#fffbeb"
                stroke="#f59e0b"
                strokeWidth="1.8"
              />
              <rect x={m.x + 12} y={m.y + 10} width={mPillW} height="20" rx="10" fill="#fef3c7" />
              <text x={m.x + 12 + mPillW / 2} y={m.y + 24} textAnchor="middle" fill="#b45309" fontSize="10.5" fontWeight="700">
                {mLabel}
              </text>
              {m.lines.map((ln, idx) => (
                <text
                  key={`ml-${idx}`}
                  x={m.x + 12}
                  y={m.y + 48 + idx * 17}
                  fill="#78350f"
                  fontSize="11.5"
                  fontWeight={idx === 0 ? "600" : "500"}
                >
                  {ln}
                </text>
              ))}
            </g>
          );
        })}

        {/* Final Destination Node (Fit-Content Pill Badge + Wrapped Subtitle) */}
        <rect
          x={destX}
          y={destY}
          width={destW}
          height={destH}
          rx="16"
          fill="#0f172a"
          stroke="#10b981"
          strokeWidth="3"
        />
        <rect x={destX + 20} y={destY + 14} width={destPillW} height="24" rx="12" fill="#10b981" />
        <text x={destX + 20 + destPillW / 2} y={destY + 30} textAnchor="middle" fill="#064e3b" fontSize="11" fontWeight="800">
          {destPillLabel}
        </text>
        <text x={destX + 20} y={destY + 64} fill="#ffffff" fontSize="22" fontWeight="800">
          {roadmap.target_job_title}
        </text>
        {destSubLines.map((ln, idx) => (
          <text
            key={`ds-${idx}`}
            x={destX + 20}
            y={destY + 86 + idx * 17}
            fill="#94a3b8"
            fontSize="12"
          >
            {ln}
          </text>
        ))}
      </svg>
    </div>
  );
}
