"""CSS for the HTML dashboard, kept apart so the generator stays readable."""

CSS = """
        :root {
            --bg: #F3F4F6;
            --panel: #FFFFFF;
            --text: #111827;
            --muted: #6B7280;
            --border: #E5E7EB;
            --ok-bg: #DCFCE7;
            --ok-text: #166534;
            --obs-bg: #FEE2E2;
            --obs-text: #991B1B;
            --warning-bg: #FEF3C7;
            --warning-text: #92400E;
        }

        * {
            box-sizing: border-box;
            -webkit-print-color-adjust: exact;
            print-color-adjust: exact;
        }

        html {
            -webkit-print-color-adjust: exact;
            print-color-adjust: exact;
        }

        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: var(--bg);
            color: var(--text);
            -webkit-print-color-adjust: exact;
            print-color-adjust: exact;
        }

        .page {
            max-width: 1200px;
            margin: 0 auto;
            padding: 32px;
        }

        header { margin-bottom: 24px; }

        h1 {
            margin: 0 0 8px;
            font-size: 34px;
        }

        h2 {
            margin: 0 0 8px;
            font-size: 22px;
        }

        .subtitle,
        .section-subtitle,
        .version-note {
            color: var(--muted);
            font-size: 15px;
        }

        .section-subtitle { font-size: 13px; }

        .version-note {
            font-size: 11px;
            margin-top: 4px;
        }

        .top-actions {
            display: flex;
            justify-content: space-between;
            gap: 16px;
            align-items: center;
            margin-bottom: 24px;
        }

        .meta-row {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }

        .meta-chip {
            display: inline-flex;
            gap: 4px;
            align-items: center;
            background: #FFFFFF;
            border: 1px solid var(--border);
            color: var(--muted);
            border-radius: 999px;
            padding: 7px 11px;
            font-size: 12px;
        }

        .meta-chip strong { color: #374151; }

        .print-button {
            border: none;
            background: #2563EB;
            color: white;
            border-radius: 999px;
            padding: 10px 15px;
            font-weight: 700;
            cursor: pointer;
            white-space: nowrap;
            box-shadow: 0 8px 18px rgba(37, 99, 235, 0.20);
        }

        .print-button:hover { background: #1D4ED8; }

        .cards {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            margin-bottom: 24px;
        }

        .card,
        .section {
            background: var(--panel);
            border: 1px solid var(--border);
            border-radius: 16px;
            box-shadow: 0 8px 18px rgba(15, 23, 42, 0.06);
        }

        .card { padding: 18px; }

        .card-label {
            color: var(--muted);
            font-size: 13px;
            margin-bottom: 8px;
        }

        .card-value {
            font-size: 22px;
            font-weight: 700;
            margin-bottom: 8px;
        }

        .card-description {
            color: var(--muted);
            font-size: 13px;
            line-height: 1.35;
        }

        .card.positive { border-left: 8px solid #16A34A; }
        .card.negative { border-left: 8px solid #DC2626; }
        .card.warning { border-left: 8px solid #F97316; }

        .section {
            padding: 22px;
            margin-bottom: 24px;
        }

        .executive-section { border-left: 8px solid #2563EB; }

        .exec-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 14px;
            margin-top: 16px;
        }

        .exec-card {
            border-radius: 14px;
            padding: 16px;
            border: 1px solid var(--border);
            background: #F9FAFB;
        }

        .exec-card.good {
            background: var(--ok-bg);
            color: var(--ok-text);
            border-color: #BBF7D0;
        }

        .exec-card.bad {
            background: var(--obs-bg);
            color: var(--obs-text);
            border-color: #FECACA;
        }

        .exec-card.warning {
            background: var(--warning-bg);
            color: var(--warning-text);
            border-color: #FDE68A;
        }

        .exec-title {
            font-weight: 700;
            margin-bottom: 8px;
        }

        .exec-text {
            font-size: 13px;
            line-height: 1.4;
        }

        .assessment {
            font-size: 18px;
            line-height: 1.45;
        }

        .section-header {
            display: flex;
            justify-content: space-between;
            gap: 16px;
            align-items: center;
            margin-bottom: 12px;
        }

        .legend {
            display: flex;
            gap: 16px;
            color: var(--muted);
            font-size: 13px;
            white-space: nowrap;
        }

        .legend span {
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }

        .legend i {
            width: 14px;
            height: 14px;
            border-radius: 4px;
            display: inline-block;
        }

        .category-legend {
            flex-wrap: wrap;
            justify-content: flex-end;
            max-width: 620px;
        }

        .legend-reference { background: #D1D5DB; }

        .chart-explanation {
            background: #F9FAFB;
            border: 1px solid var(--border);
            border-radius: 12px;
            color: #374151;
            font-size: 13px;
            line-height: 1.4;
            padding: 10px 12px;
            margin: 10px 0;
        }

        .chart-takeaway {
            border-radius: 12px;
            font-size: 13px;
            font-weight: 700;
            line-height: 1.35;
            padding: 9px 12px;
            margin: 8px 0 10px;
        }

        .chart-takeaway.good {
            background: var(--ok-bg);
            color: var(--ok-text);
            border: 1px solid #BBF7D0;
        }

        .chart-takeaway.bad {
            background: var(--obs-bg);
            color: var(--obs-text);
            border: 1px solid #FECACA;
        }

        .chart-takeaway.neutral {
            background: #E5E7EB;
            color: #374151;
            border: 1px solid #D1D5DB;
        }

        .validation-banner {
            border-radius: 12px;
            font-size: 14px;
            line-height: 1.45;
            padding: 12px 16px;
            margin-bottom: 24px;
        }

        .validation-banner.ok {
            background: var(--ok-bg);
            color: var(--ok-text);
            border: 1px solid #BBF7D0;
        }

        .validation-banner.bad {
            background: var(--obs-bg);
            color: var(--obs-text);
            border: 2px solid #DC2626;
            font-weight: 600;
        }

        .validation-banner.partial {
            background: var(--warning-bg);
            color: var(--warning-text);
            border: 2px solid #F59E0B;
        }

        .validation-banner ul {
            margin: 8px 0 0;
            padding-left: 20px;
        }

        .page-footer {
            color: var(--muted);
            font-size: 12px;
            text-align: center;
            padding: 8px 0 24px;
        }

        .axis-row {
            position: relative;
            height: 24px;
            margin: 0 182px 8px 217px;
            border-bottom: 1px solid var(--border);
        }

        .axis-tick {
            position: absolute;
            transform: translateX(-50%);
            bottom: 4px;
            color: var(--muted);
            font-size: 11px;
            white-space: nowrap;
        }

        .axis-tick.zero {
            color: #111827;
            font-weight: 700;
        }

        .separated-chart {
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        .bar-row,
        .comparison-line {
            display: grid;
            grid-template-columns: 190px 1fr 155px;
            gap: 12px;
            align-items: center;
        }

        .chart-card,
        .chart-item {
            background: #F9FAFB;
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            box-shadow: inset 4px 0 0 var(--category-color, #CBD5E1);
        }

        .comparison-group {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }

        .comparison-title-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            margin-bottom: 2px;
        }

        .comparison-title,
        .bar-label {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .comparison-title { font-weight: 700; }

        .comparison-status {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 5px 9px;
            font-size: 12px;
            font-weight: 700;
            white-space: nowrap;
        }

        .comparison-status.good {
            background: var(--ok-bg);
            color: var(--ok-text);
        }

        .comparison-status.bad {
            background: var(--obs-bg);
            color: var(--obs-text);
        }

        .comparison-status.neutral {
            background: #E5E7EB;
            color: #374151;
        }

        .category-dot {
            width: 11px;
            height: 11px;
            border-radius: 999px;
            display: inline-block;
            flex: 0 0 auto;
        }

        .comparison-label,
        .bar-label {
            color: var(--muted);
            font-size: 13px;
        }

        .bar-area {
            position: relative;
            height: 28px;
            background: #FFFFFF;
            border-radius: 999px;
            overflow: hidden;
            border: 1px solid var(--border);
        }

        .milestone-line {
            position: absolute;
            top: 0;
            bottom: 0;
            width: 1px;
            background: #E5E7EB;
            z-index: 1;
        }

        .milestone-line.zero {
            width: 2px;
            background: #111827;
            opacity: 0.35;
            z-index: 3;
        }

        .bar {
            position: absolute;
            top: 0;
            height: 100%;
            z-index: 2;
        }

        .bar-positive { border-radius: 0 999px 999px 0; }
        .bar-negative { border-radius: 999px 0 0 999px; }
        .bar-full { border-radius: 999px; }

        .bar-value {
            font-size: 13px;
            font-weight: 700;
            text-align: right;
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        th, td {
            text-align: left;
            padding: 12px;
            border-bottom: 1px solid var(--border);
            vertical-align: top;
        }

        th {
            background: #F9FAFB;
            font-size: 13px;
            color: #374151;
        }

        td {
            font-size: 14px;
            line-height: 1.35;
        }

        .badge {
            display: inline-block;
            padding: 5px 9px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
        }

        .badge.ok {
            background: var(--ok-bg);
            color: var(--ok-text);
        }

        .badge.obs {
            background: var(--obs-bg);
            color: var(--obs-text);
        }

        @media print {
            @page {
                size: A4 portrait;
                margin: 8mm;
            }

            body {
                background: white;
                -webkit-print-color-adjust: exact;
                print-color-adjust: exact;
                font-size: 12px;
            }

            .print-button {
                display: none;
            }

            .page {
                max-width: none;
                padding: 0;
            }

            header {
                margin-bottom: 10px;
            }

            h1 {
                font-size: 26px;
                margin-bottom: 4px;
            }

            h2 {
                font-size: 18px;
                margin-bottom: 6px;
            }

            .subtitle,
            .section-subtitle {
                font-size: 11px;
            }

            .version-note {
                font-size: 9px;
            }

            .top-actions {
                margin-bottom: 10px;
            }

            .meta-chip {
                padding: 4px 8px;
                font-size: 10px;
            }

            .cards {
                grid-template-columns: repeat(4, 1fr);
                gap: 8px;
                margin-bottom: 10px;
            }

            .card {
                padding: 10px;
                border-radius: 10px;
            }

            .card-label {
                font-size: 10px;
                margin-bottom: 4px;
            }

            .card-value {
                font-size: 16px;
                margin-bottom: 4px;
            }

            .card-description {
                font-size: 10px;
                line-height: 1.25;
            }

            .section,
            .card,
            .chart-card,
            .chart-item,
            .exec-card {
                box-shadow: none;
                break-inside: avoid;
                page-break-inside: avoid;
            }

            .section {
                padding: 14px;
                margin-bottom: 10px;
                border-radius: 10px;
            }

            .executive-section {
                border-left-width: 5px;
            }

            .exec-grid {
                grid-template-columns: repeat(4, 1fr);
                gap: 8px;
                margin-top: 10px;
            }

            .exec-card {
                padding: 10px;
                border-radius: 10px;
            }

            .exec-title {
                font-size: 11px;
                margin-bottom: 4px;
            }

            .exec-text {
                font-size: 10px;
                line-height: 1.25;
            }

            .assessment {
                font-size: 14px;
                line-height: 1.35;
            }

            table th,
            table td {
                padding: 7px;
                font-size: 10.5px;
                line-height: 1.25;
            }

            .badge {
                padding: 3px 7px;
                font-size: 10px;
            }

            .section-header {
                margin-bottom: 8px;
                gap: 8px;
            }

            .legend {
                gap: 8px;
                font-size: 10px;
                white-space: normal;
            }

            .legend i {
                width: 10px;
                height: 10px;
            }

            .chart-explanation {
                font-size: 9.5px;
                line-height: 1.25;
                padding: 6px 8px;
                margin: 6px 0;
                border-radius: 8px;
            }

            .chart-takeaway {
                font-size: 10px;
                line-height: 1.25;
                padding: 6px 8px;
                margin: 5px 0 7px;
                border-radius: 8px;
            }

            .axis-row {
                position: static;
                display: flex;
                justify-content: space-between;
                align-items: center;
                height: auto;
                margin: 4px 130px 6px 168px;
                padding: 3px 0;
                border-bottom: none;
                border-radius: 7px;
                background: #F9FAFB;
                border: 1px solid #E5E7EB;
            }

            .axis-tick {
                position: static;
                transform: none;
                bottom: auto;
                color: #374151;
                font-size: 9px;
                line-height: 1;
                white-space: nowrap;
            }

            .axis-tick.zero {
                color: #111827;
                font-weight: 800;
            }

            .separated-chart {
                gap: 7px;
            }

            .bar-row,
            .comparison-line {
                grid-template-columns: 150px 1fr 112px;
                gap: 8px;
            }

            .chart-card,
            .chart-item {
                padding: 9px;
                border-radius: 10px;
                box-shadow: inset 3px 0 0 var(--category-color, #CBD5E1);
            }

            .comparison-group {
                gap: 6px;
            }

            .comparison-title-row {
                margin-bottom: 0;
            }

            .comparison-title {
                font-size: 12px;
            }

            .comparison-label,
            .bar-label {
                font-size: 10.5px;
            }

            .comparison-status {
                padding: 3px 7px;
                font-size: 10px;
            }

            .category-dot {
                width: 8px;
                height: 8px;
            }

            .bar-area {
                height: 20px;
                border: 1px solid #CBD5E1;
                background: #FFFFFF;
            }

            .bar-value {
                font-size: 10.5px;
            }

            .bar,
            .milestone-line,
            .meta-chip,
            .badge,
            .exec-card,
            .card {
                -webkit-print-color-adjust: exact;
                print-color-adjust: exact;
            }
        }

        @media (max-width: 900px) {
            .top-actions {
                align-items: flex-start;
                flex-direction: column;
            }

            .cards,
            .exec-grid {
                grid-template-columns: repeat(2, 1fr);
            }

            .section-header,
            .comparison-title-row {
                align-items: flex-start;
                flex-direction: column;
            }

            .axis-row { display: none; }

            .bar-row,
            .comparison-line {
                grid-template-columns: 1fr;
            }

            .bar-value { text-align: left; }
        }
"""
