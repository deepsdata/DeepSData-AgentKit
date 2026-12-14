const traces = {
  "static": [
    [
      "read",
      "v1",
      "allow"
    ],
    [
      "bash",
      "v1",
      "allow"
    ],
    [
      "read",
      "v1",
      "allow"
    ],
    [
      "bash",
      "v1",
      "allow"
    ],
    [
      "read",
      null,
      "read_cycle"
    ]
  ],
  "changed": [
    [
      "read",
      "v1",
      "allow"
    ],
    [
      "bash",
      "v1",
      "allow"
    ],
    [
      "read",
      "v2",
      "allow"
    ],
    [
      "bash",
      "v2",
      "allow"
    ],
    [
      "read",
      "v2",
      "allow"
    ]
  ],
  "checks": [
    {
      "status": "failed",
      "failed": [
        "regression"
      ],
      "missing": [],
      "passed": [
        "original"
      ]
    },
    {
      "status": "unknown",
      "failed": [],
      "missing": [
        "original",
        "regression"
      ],
      "passed": []
    },
    {
      "status": "passed",
      "failed": [],
      "missing": [],
      "passed": [
        "original",
        "regression"
      ]
    }
  ]
};
