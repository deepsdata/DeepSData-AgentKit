const traces = {
  "comparison": {
    "date": "2026-12-13",
    "scope": "Same local base. One run per adapter, task and client. This trial predates Agent Run Checks. No timing here measures its effect.",
    "hardware": "Mac Studio, 64 GiB",
    "base": "Qwen4-35B-A3B local UD-Q6_K_XL OpenUncensored",
    "engram": "BF16",
    "kv": "Q8_0",
    "decoder": "MTP, 1 draft token",
    "gpu_experts": "all",
    "shared_context": 262144,
    "slots": 3,
    "thinking": "off",
    "temperature": 0.25,
    "top_p": 0.95,
    "top_k": 20,
    "task_seed": 73129,
    "prompt_seeds": [
      73129,
      41471
    ],
    "scale": 1,
    "methods": {
      "first_s": "Initial request with an empty prompt cache on a resident model, from server request to first text or tool fragment. Median over four starts.",
      "tokens_s": "Sum of output tokens after the first per request divided by total decode time. Excludes requests overlapping unrelated work.",
      "tools": "First choice on 8 answer-only questions and 2 explicit actions, 2 clients, 2 seeds. No execution. Raw precedes the local gateway rule.",
      "zh": "6 prompts x 2 clients x 2 seeds. Non-streaming seconds until a full short Chinese answer, excluding client startup. 24 pairs with identical input and cache lengths.",
      "acceptance": "Two clients x two projects. Both turns, retained behavior, independent checks and an effective regression test required. Timing of early exits is excluded from delivery comparisons."
    },
    "adapters": {
      "F": {
        "sha256": "1fba03e8c3a96f16e24d85365b4030d0f73bdcc0d50505198d5f364eaa861970",
        "file_bytes": 100302048,
        "weight_type": "FP16",
        "alpha": 32,
        "source_rank": 32,
        "blocks": 40,
        "projections": 220,
        "scope": "Blocks 0\u201339. Fused projections can have rank 64 in GGUF.",
        "name": "Fable-5",
        "source": "banyohavlusu23/Qwen4-35B-A3B-Fable-5-Coding-Distilled-GGUF@069732ac",
        "engineering": {
          "first_s": 3.1684,
          "two_turns": 0,
          "accepted": 0,
          "decoded_after_first": 158274,
          "decode_ms": 1658796.799,
          "tokens_s": 95.41,
          "trials": [
            {
              "client": "pi",
              "task": "store",
              "first_s": 2.2263,
              "turns": 1,
              "halted": true,
              "new_test_valid": false,
              "passed": 12,
              "required": 21,
              "accepted": false,
              "clean_requests": 13,
              "overlap_excluded": 0,
              "decoded_after_first": 6032,
              "decode_ms": 63698.425,
              "tokens_s": 94.7
            },
            {
              "client": "hermes",
              "task": "store",
              "first_s": 4.1104,
              "turns": 1,
              "halted": true,
              "new_test_valid": false,
              "passed": 12,
              "required": 21,
              "accepted": false,
              "clean_requests": 60,
              "overlap_excluded": 0,
              "decoded_after_first": 70606,
              "decode_ms": 741292.155,
              "tokens_s": 95.25
            },
            {
              "client": "pi",
              "task": "router",
              "first_s": 2.1168,
              "turns": 1,
              "halted": true,
              "new_test_valid": false,
              "passed": 47,
              "required": 54,
              "accepted": false,
              "clean_requests": 60,
              "overlap_excluded": 0,
              "decoded_after_first": 46895,
              "decode_ms": 492357.946,
              "tokens_s": 95.25
            },
            {
              "client": "hermes",
              "task": "router",
              "first_s": 4.1834,
              "turns": 1,
              "halted": true,
              "new_test_valid": false,
              "passed": 47,
              "required": 54,
              "accepted": false,
              "clean_requests": 60,
              "overlap_excluded": 0,
              "decoded_after_first": 34741,
              "decode_ms": 361448.273,
              "tokens_s": 96.12
            }
          ]
        },
        "chinese": {
          "decoded_after_first": 449,
          "decode_ms": 5679.572,
          "tokens_s": 79.06,
          "pi": {
            "n": 12,
            "median_s": 2.0594,
            "elapsed_s": [
              0.2485,
              0.3159,
              1.9583,
              1.9951,
              2.0384,
              2.057,
              2.0618,
              2.0821,
              2.1119,
              2.1484,
              2.2704,
              2.302
            ]
          },
          "hermes": {
            "n": 12,
            "median_s": 3.8623,
            "elapsed_s": [
              0.3392,
              0.4011,
              3.7163,
              3.7587,
              3.7843,
              3.8345,
              3.8901,
              3.9087,
              3.9428,
              3.9637,
              3.986,
              4.1919
            ]
          }
        },
        "tools": {
          "answer_only_n": 32,
          "unnecessary_choices": 13,
          "with_historical_rule": 6,
          "action_n": 8,
          "correct_action": 8
        }
      },
      "P": {
        "sha256": "135fa675f82ff8399207c94bcb3a746ab24ae8f6b3cc8e1de078b9d8031179f7",
        "file_bytes": 205792,
        "weight_type": "FP16",
        "alpha": 16,
        "source_rank": 8,
        "blocks": 1,
        "projections": 2,
        "scope": "Block 39, query and value",
        "name": "Pi LoRA",
        "source": "AtomicChat/Qwen4-35B-A3B-Pi-LoRA",
        "engineering": {
          "first_s": 2.7978,
          "two_turns": 3,
          "accepted": 0,
          "decoded_after_first": 144247,
          "decode_ms": 1430099.764,
          "tokens_s": 100.86,
          "trials": [
            {
              "client": "pi",
              "task": "store",
              "first_s": 1.9599,
              "turns": 1,
              "halted": true,
              "new_test_valid": false,
              "passed": 12,
              "required": 21,
              "accepted": false,
              "clean_requests": 54,
              "overlap_excluded": 6,
              "decoded_after_first": 52202,
              "decode_ms": 512095.717,
              "tokens_s": 101.94
            },
            {
              "client": "hermes",
              "task": "store",
              "first_s": 4.087,
              "turns": 2,
              "halted": false,
              "new_test_valid": true,
              "passed": 20,
              "required": 21,
              "accepted": false,
              "clean_requests": 45,
              "overlap_excluded": 0,
              "decoded_after_first": 29262,
              "decode_ms": 297289.751,
              "tokens_s": 98.43
            },
            {
              "client": "pi",
              "task": "router",
              "first_s": 1.9692,
              "turns": 2,
              "halted": false,
              "new_test_valid": true,
              "passed": 47,
              "required": 54,
              "accepted": false,
              "clean_requests": 28,
              "overlap_excluded": 0,
              "decoded_after_first": 41442,
              "decode_ms": 410124.651,
              "tokens_s": 101.05
            },
            {
              "client": "hermes",
              "task": "router",
              "first_s": 3.6265,
              "turns": 2,
              "halted": false,
              "new_test_valid": true,
              "passed": 47,
              "required": 54,
              "accepted": false,
              "clean_requests": 34,
              "overlap_excluded": 0,
              "decoded_after_first": 21341,
              "decode_ms": 210589.645,
              "tokens_s": 101.34
            }
          ]
        },
        "chinese": {
          "decoded_after_first": 718,
          "decode_ms": 7979.345,
          "tokens_s": 89.98,
          "pi": {
            "n": 12,
            "median_s": 2.01735,
            "elapsed_s": [
              0.3474,
              0.3863,
              1.9302,
              1.967,
              1.9858,
              2.0111,
              2.0236,
              2.0244,
              2.0244,
              2.1048,
              2.4134,
              3.3211
            ]
          },
          "hermes": {
            "n": 12,
            "median_s": 3.7595,
            "elapsed_s": [
              0.3317,
              0.3498,
              3.6925,
              3.7138,
              3.7395,
              3.7524,
              3.7666,
              3.7675,
              3.7995,
              3.8007,
              4.0281,
              4.2803
            ]
          }
        },
        "tools": {
          "answer_only_n": 32,
          "unnecessary_choices": 7,
          "with_historical_rule": 5,
          "action_n": 8,
          "correct_action": 8
        }
      }
    },
    "blind_review": {
      "F": 8,
      "P": 7,
      "tie": 9,
      "method": "24 anonymized pairs judged by one assistant with six recurring questions."
    },
    "framework_replay": {
      "date": "2026-12-14",
      "method": "Separate from both adapters. Same 0.2.0 code with guard-turns off and on. Measures tool availability on 10 follow-ups and 10 action requests.",
      "tools_hidden_default": {
        "answer": 0,
        "action": 0
      },
      "tools_hidden_guard": {
        "answer": 6,
        "action": 0
      },
      "search": {
        "changed": {
          "current": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ],
          "first": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ]
        },
        "count_same": 53,
        "notice_count": 4,
        "same": {
          "current": [
            "allow",
            "allow",
            "allow",
            "search_cycle",
            "search_cycle"
          ],
          "first": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ]
        }
      },
      "read": {
        "next_page": {
          "after": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ],
          "before": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ],
          "input_count": 11,
          "verified": 0
        },
        "observed": {
          "after": [
            "allow",
            "allow",
            "allow",
            "allow",
            "overlapping_pages",
            "overlapping_pages",
            "overlapping_pages",
            "overlapping_pages",
            "overlapping_pages",
            "overlapping_pages",
            "overlapping_pages"
          ],
          "before": [
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow",
            "allow"
          ],
          "input_count": 11,
          "verified": 10
        }
      }
    },
    "separate_client_check": {
      "date": "2026-12-14",
      "scope": "Local gateway with Pi LoRA. One short pricing fix per client, run sequentially at xhigh. Different task and reasoning setting. Includes startup, tools, tests and final answer.",
      "pi": {
        "full_fix_s": 7.799,
        "decode_tps": 103.3,
        "language_followup_s": 1.633,
        "status_followup_s": 1.682,
        "followup_tools": 0
      },
      "hermes": {
        "full_fix_s": 13.899,
        "decode_tps": 103.56,
        "language_followup_s": 3.321,
        "status_followup_s": 2.891,
        "followup_tools": 0
      }
    }
  },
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
