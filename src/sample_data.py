"""Built-in Demo Course Pack PDF Generator.

Creates realistic multi-page university study PDFs (DSA, Operating Systems, DBMS)
plus a realistic Previous Year Question Paper (PYQ) PDF so users can test every
module of ScholarRAG Pro immediately with one click.
"""

from __future__ import annotations

from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer


DEMO_DOCUMENTS: dict[str, dict] = {
    "Data_Structures_and_Algorithms.pdf": {
        "doc_type": "study_material",
        "pages": [
            (
                "UNIT 1: Asymptotic Analysis and Recurrence Relations",
                [
                    "Asymptotic notation provides a mathematical framework to describe the limiting behavior of algorithm running times as input size n grows toward infinity. Big-O notation O(g(n)) represents an asymptotic upper bound, Omega(g(n)) represents an asymptotic lower bound, and Theta(g(n)) represents a tight bound when both upper and lower bounds match up to constant factors.",
                    "Recurrence relations express the running time T(n) of divide-and-conquer algorithms in terms of smaller subproblems. The Master Theorem solves recurrences of the form T(n) = a*T(n/b) + f(n) where a >= 1 and b > 1. Comparing f(n) with n^(log_b a) yields three cases: Case 1 (leaf-dominated) gives Theta(n^(log_b a)); Case 2 (balanced) gives Theta(n^(log_b a) * log n); Case 3 (root-dominated with regularity condition) gives Theta(f(n)).",
                    "Common examples: Binary Search has T(n) = T(n/2) + O(1) yielding O(log n). Merge Sort has T(n) = 2T(n/2) + O(n) yielding Theta(n log n) in best, average, and worst cases. QuickSort averages O(n log n) with random pivot selection, but degrades to O(n^2) on already sorted inputs with naive pivot choices.",
                ],
            ),
            (
                "UNIT 2: Balanced Binary Search Trees and Heaps",
                [
                    "A Binary Search Tree (BST) maintains the invariant that for any node x, all keys in its left subtree are smaller than x.key and all keys in its right subtree are greater. Unbalanced BSTs can degenerate into linked lists of height O(n), making search, insertion, and deletion O(n).",
                    "AVL Trees enforce strict height balance: for every node, the balance factor BF = height(left) - height(right) must be in {-1, 0, +1}. When an insertion or deletion violates this invariant, rotations restore balance in O(1) pointer updates: LL (single right rotation), RR (single left rotation), LR (left-right double rotation), and RL (right-left double rotation). This guarantees O(log n) worst-case height.",
                    "Red-Black Trees relax balance constraints by coloring nodes red or black such that no red node has a red child and every root-to-leaf path has the same black-height. This ensures height <= 2*log2(n+1) with fewer rotations than AVL trees, making them ideal for write-heavy maps and sets.",
                    "Binary Heaps are complete binary trees stored compactly in arrays where parent(i) = floor((i-1)/2). Build-Heap runs in O(n) time via bottom-up heapify, while extract-min/max and insert run in O(log n). Priority queues implemented with binary heaps power Dijkstra's shortest path algorithm and Huffman coding.",
                ],
            ),
            (
                "UNIT 3: Graph Algorithms and Dynamic Programming",
                [
                    "Graphs G = (V, E) are represented via Adjacency Lists (O(V+E) space, ideal for sparse graphs) or Adjacency Matrices (O(V^2) space, O(1) edge lookup). Breadth-First Search (BFS) uses a FIFO queue and finds shortest paths in unweighted graphs in O(V+E) time. Depth-First Search (DFS) uses recursion or a stack to classify edges (tree, back, forward, cross), detect cycles, perform topological sorting on DAGs, and find Strongly Connected Components (Kosaraju's or Tarjan's algorithm).",
                    "Dijkstra's algorithm solves single-source shortest paths for graphs with non-negative edge weights in O((V + E) log V) using a min-heap. For graphs with negative edge weights, the Bellman-Ford algorithm relaxes all edges V-1 times in O(VE) time and detects negative-weight cycles on the V-th iteration.",
                    "Minimum Spanning Trees (MST) connect all vertices with minimum total edge weight. Kruskal's algorithm sorts edges by weight and uses Disjoint Set Union (Union-Find with path compression and union by rank) in O(E log E). Prim's algorithm grows a single tree greedily using a min-priority queue.",
                    "Dynamic Programming (DP) applies to problems exhibiting Optimal Substructure and Overlapping Subproblems. Classic DP problems include 0/1 Knapsack (O(nW) pseudo-polynomial), Longest Common Subsequence (O(mn)), Matrix Chain Multiplication (O(n^3)), and Floyd-Warshall all-pairs shortest paths (O(V^3)). Memoization (top-down) caches recursive calls, while tabulation (bottom-up) fills tables iteratively.",
                ],
            ),
        ],
    },
    "Operating_Systems_Notes.pdf": {
        "doc_type": "study_material",
        "pages": [
            (
                "UNIT 1: Process Management and CPU Scheduling",
                [
                    "A process is a program in execution, represented in the kernel by a Process Control Block (PCB) containing process state, program counter, CPU registers, scheduling priority, memory limits, and open file descriptors. Processes transition through New, Ready, Running, Waiting (Blocked), and Terminated states.",
                    "Context switching saves the CPU state of the outgoing process into its PCB and loads the state of the incoming process. Threads (lightweight processes) share code, data, and heap segments within a process while maintaining independent stacks and registers, making thread switching significantly faster than process switching.",
                    "CPU Scheduling algorithms optimize turnaround time, waiting time, response time, and CPU utilization. First-Come First-Served (FCFS) is non-preemptive and suffers from the Convoy Effect. Shortest Job First (SJF) and its preemptive counterpart Shortest Remaining Time First (SRTF) minimize average waiting time but can cause starvation of long jobs. Round Robin (RR) assigns a fixed time quantum q, ensuring fairness and low response time for interactive systems. Multilevel Feedback Queues dynamically adjust priority based on CPU burst behavior.",
                ],
            ),
            (
                "UNIT 2: Synchronization and Deadlocks",
                [
                    "A race condition occurs when multiple concurrent threads access shared mutable state without proper coordination, making the final outcome depend on execution order. The Critical Section Problem requires three properties: Mutual Exclusion, Progress, and Bounded Waiting.",
                    "Hardware primitives like Test-and-Set and Compare-and-Swap enable lock-free algorithms and spinlocks. Semaphores (counting and binary) provide wait(P) and signal(V) operations. Mutex locks enforce ownership so only the locking thread may unlock. Classic synchronization problems include Producer-Consumer (Bounded Buffer), Readers-Writers, and Dining Philosophers.",
                    "Deadlock occurs when a set of processes are permanently blocked waiting for resources held by each other. Coffman's four necessary conditions for deadlock are: (1) Mutual Exclusion, (2) Hold and Wait, (3) No Preemption, and (4) Circular Wait. Deadlock handling strategies include Prevention (breaking one of the four conditions), Avoidance (Banker's Algorithm checking safe states), Detection & Recovery, and Ostrich approach.",
                ],
            ),
            (
                "UNIT 3: Memory Management and Virtual Memory",
                [
                    "Contiguous memory allocation suffers from external fragmentation, mitigated by compaction or non-contiguous schemes like Paging and Segmentation. Paging divides physical memory into fixed-size frames and logical memory into equal-sized pages, eliminating external fragmentation while introducing minor internal fragmentation on the last page.",
                    "Address translation uses a Page Table cached in a high-speed hardware Translation Lookaside Buffer (TLB). Effective Access Time (EAT) = h*(t_tlb + t_mem) + (1 - h)*(t_tlb + 2*t_mem), where h is the TLB hit ratio. Multi-level page tables and inverted page tables reduce page table memory overhead for 64-bit address spaces.",
                    "Demand Paging loads pages into RAM only when referenced; accessing a non-resident page triggers a Page Fault handled by the OS. Page replacement algorithms include FIFO (which suffers from Belady's Anomaly), Optimal (Belady's MIN, theoretical benchmark), and Least Recently Used (LRU, approximated in hardware via Clock/Second-Chance algorithms). Excessive paging activity where CPU utilization drops sharply is called Thrashing, controlled via Working-Set models or Page-Fault Frequency monitoring.",
                ],
            ),
        ],
    },
    "DBMS_Core_Concepts.pdf": {
        "doc_type": "study_material",
        "pages": [
            (
                "UNIT 1: Relational Model, Keys, and Normalization",
                [
                    "The Relational Database Model organizes data into relations (tables) consisting of tuples (rows) and attributes (columns). Key constraints include Superkey, Candidate Key (minimal superkey), Primary Key (chosen candidate key, NOT NULL and unique), and Foreign Key (enforcing referential integrity across tables).",
                    "Functional Dependencies (FDs) X -> Y state that if two tuples agree on attribute set X, they must agree on Y. Normalization eliminates insertion, update, and deletion anomalies through lossless-join and dependency-preserving decompositions.",
                    "Normal Forms progression: First Normal Form (1NF) enforces atomic attribute values. Second Normal Form (2NF) removes partial dependencies on composite primary keys. Third Normal Form (3NF) removes transitive dependencies (for every non-trivial FD X -> A, either X is a superkey or A is a prime attribute). Boyce-Codd Normal Form (BCNF) strengthens 3NF by requiring X to be a superkey for every non-trivial FD X -> A, always guaranteeing lossless join though occasionally sacrificing dependency preservation.",
                ],
            ),
            (
                "UNIT 2: Transactions, ACID Properties, and Concurrency Control",
                [
                    "A database transaction is a logical unit of work that must satisfy ACID properties: Atomicity (all-or-nothing via undo logging), Consistency (preserves database invariants), Isolation (concurrent execution appears serial), and Durability (committed changes survive crashes via redo logging and Write-Ahead Logging).",
                    "Conflict Serializability tests whether a concurrent schedule is equivalent to some serial schedule by checking if its precedence (serialization) graph is acyclic. Recoverable schedules ensure a transaction commits only after all transactions whose data it read have committed; Cascadeless (ACA) schedules prevent dirty reads entirely.",
                    "Two-Phase Locking (2PL) enforces a growing phase (acquiring locks) followed by a shrinking phase (releasing locks), guaranteeing conflict serializability. Strict 2PL holds all exclusive (X) locks until commit/abort, preventing cascading rollbacks. Multi-Version Concurrency Control (MVCC) maintains multiple tuple snapshots so readers never block writers, widely used in PostgreSQL and InnoDB.",
                ],
            ),
            (
                "UNIT 3: Indexing, B+ Trees, and Query Optimization",
                [
                    "Database indexes accelerate data retrieval by reducing disk I/O operations. Primary/clustered indexes determine physical tuple order, whereas secondary/non-clustered indexes store pointers to data records.",
                    "B+ Trees are self-balancing multi-way search trees optimized for block-oriented disk storage. All data pointers reside exclusively in leaf nodes, which are linked sequentially as a doubly linked list. This design increases internal node fan-out (lowering tree height to 3-4 levels even for millions of rows) and enables fast range queries via sequential leaf scans.",
                    "Query optimization transforms SQL into an efficient relational algebra execution plan using cost-based estimation (catalog statistics, histograms, selectivity). Join algorithms include Nested-Loop Join, Block Nested-Loop Join, Sort-Merge Join (optimal for sorted inputs), and Hash Join (O(M+N) for equi-joins when build table fits in memory).",
                ],
            ),
        ],
    },
    "CS_Endsem_PYQ_2025.pdf": {
        "doc_type": "pyq",
        "pages": [
            (
                "UNIVERSITY END-SEMESTER EXAMINATION 2025 - COMPUTER SCIENCE CORE",
                [
                    "Course Code: CS301 | Time: 3 Hours | Maximum Marks: 70",
                    "SECTION A - Short Answer Questions (5 x 2 = 10 Marks)",
                    "Q1. Define Big-O, Omega, and Theta asymptotic notations with one example each. [2 Marks]",
                    "Q2. State Coffman's four necessary conditions for deadlock. [2 Marks]",
                    "Q3. Distinguish between 3NF and BCNF with a brief functional dependency rule. [2 Marks]",
                    "Q4. What is Belady's Anomaly? Name a page replacement algorithm that suffers from it. [2 Marks]",
                    "Q5. Why are B+ Trees preferred over Binary Search Trees for database disk indexing? [2 Marks]",
                    "SECTION B - Analytical and Problem-Solving Questions (6 x 5 = 30 Marks)",
                    "Q6. Solve T(n) = 2T(n/2) + n using the Master Theorem and compare Merge Sort with QuickSort worst-case complexity. [5 Marks]",
                    "Q7. Explain AVL Tree rotations (LL, RR, LR, RL) with balance factor conditions. [5 Marks]",
                    "Q8. Compare Dijkstra's algorithm and Bellman-Ford algorithm in terms of negative weights and time complexity. [5 Marks]",
                    "Q9. Calculate Effective Access Time (EAT) for a paging system with TLB hit ratio h = 90%, TLB access 10 ns, and memory access 100 ns. Explain how TLB reduces overhead. [5 Marks]",
                    "Q10. Explain Two-Phase Locking (2PL) vs Strict 2PL and why Strict 2PL avoids cascading rollbacks. [5 Marks]",
                    "Q11. Compare Round Robin, SJF, and FCFS CPU scheduling with respect to Convoy Effect and starvation. [5 Marks]",
                    "SECTION C - Long Descriptive / Design Questions (3 x 10 = 30 Marks)",
                    "Q12. (a) Explain Dynamic Programming principles (Optimal Substructure and Overlapping Subproblems) using the 0/1 Knapsack problem. (b) Contrast Kruskal's and Prim's MST algorithms. [10 Marks]",
                    "Q13. Describe ACID properties of database transactions, conflict serializability using precedence graphs, and how Write-Ahead Logging ensures atomicity and durability. [10 Marks]",
                    "Q14. Discuss Deadlock Avoidance (Banker's Algorithm) and Virtual Memory Thrashing, explaining how Working-Set models stabilize system throughput. [10 Marks]",
                ],
            ),
        ],
    },
}


def generate_demo_pdfs(output_dir: Path) -> list[tuple[str, bytes, str]]:
    """Generate demo PDFs on disk and return list of (filename, bytes, doc_type)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "UnitHeading",
        parent=styles["Heading2"],
        fontSize=13,
        spaceAfter=10,
        textColor="#1B365D",
    )
    body_style = ParagraphStyle(
        "AcademicBody",
        parent=styles["BodyText"],
        fontSize=10.5,
        leading=15,
        spaceAfter=8,
    )

    generated: list[tuple[str, bytes, str]] = []
    for filename, meta in DEMO_DOCUMENTS.items():
        pdf_path = output_dir / filename
        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            rightMargin=0.8 * inch,
            leftMargin=0.8 * inch,
            topMargin=0.8 * inch,
            bottomMargin=0.8 * inch,
        )
        story = []
        pages = meta["pages"]
        for page_idx, (heading, paragraphs) in enumerate(pages):
            story.append(Paragraph(heading, title_style))
            story.append(Spacer(1, 4))
            for para in paragraphs:
                safe_para = para.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(safe_para, body_style))
            if page_idx < len(pages) - 1:
                story.append(PageBreak())
        doc.build(story)
        generated.append((filename, pdf_path.read_bytes(), meta["doc_type"]))

    return generated
