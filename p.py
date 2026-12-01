#!/usr/bin/env python3
"""
codegen.py - generate C++ data-structure code from a function signature.

Type a signature (or just a name) and get working C++ back, together with
every helper function, struct and global it depends on.

    python codegen.py "node* insert(node* root, int key)"
    python codegen.py "Node* add(Node* t, int value)" --topic avl
    python codegen.py dijkstra
    python codegen.py "avl insert"         (a topic word works as a hint)
    python codegen.py extractMin            (heap switches to a min-heap)
    python codegen.py "bool find(node* r, int x)" --full -o find.cpp
    python codegen.py insert preorder deleteNode --topic avl --full
                                           (several at once = one program)
    python codegen.py Q3.cpp               (FILE MODE: fills empty functions like
                                            "node* deleteNode(node* root, int key) {}"
                                            inside Q3.cpp, old version kept as Q3.cpp.bak)
    python codegen.py --list               (everything it knows)
    python codegen.py --list graph         (one topic)
    python codegen.py                      (interactive mode)

Topics: bst, avl, heap, chaining, linear, quadratic, double, graph, backtracking

-----------------------------------------------------------------------
SCRIPTING IDEAS USED IN THIS FILE (read these as you go)
  1. A dataclass to hold each snippet (Snippet).
  2. string.Template for "fill in the blanks" text: ${name} placeholders.
     (str.format would clash with C++'s { } braces; Template uses $.)
  3. A dictionary used as a lookup table (REGISTRY, NAME_INDEX).
  4. Regular expressions (re) to pull apart a C++ signature.
  5. Recursion + a visited set to collect dependencies in the right order.
     This is exactly DFS topological sort from your graphs lab.
  6. difflib for "did you mean ...?" suggestions.
  7. argparse for command-line options, and an input() loop for
     interactive mode.
-----------------------------------------------------------------------
"""

import argparse
import difflib
import os
import re
import sys
from dataclasses import dataclass, field
from string import Template


# =====================================================================
#  1. THE SNIPPET TYPE
# =====================================================================
@dataclass
class Snippet:
    key: str                 # "topic.name", e.g. "avl.insert"
    code: str                # C++ with ${placeholders}
    params: tuple = ()       # placeholder names for the parameters, in order
    deps: tuple = ()         # keys of snippets that must come first
    aliases: tuple = ()      # other names people use for this function
    desc: str = ""           # one line for --list
    default_fn: str = ""     # default function name (may use ${Mode})
    whole: bool = False      # True = a complete program with its own main()

    @property
    def topic(self):
        return self.key.split(".")[0]

    @property
    def name(self):
        return self.key.split(".")[1]


REGISTRY = {}                # key -> Snippet


def add(key, code, params=(), deps=(), aliases=(), desc="", default_fn="", whole=False):
    """Register one snippet. Called many times below to build the library."""
    REGISTRY[key] = Snippet(key, code.strip("\n"), tuple(params), tuple(deps),
                            tuple(aliases), desc, default_fn or key.split(".")[1], whole)


# Topic order decides ties when a name exists in several topics.
TOPIC_ORDER = ["bst", "avl", "heap", "chaining", "linear", "quadratic",
               "double", "graph", "backtracking", "sorting", "lab11"]

# Words in the user's input that point at a topic.
TOPIC_HINTS = {
    "bst": ["bst", "tree", "binary"],
    "avl": ["avl", "rotate", "balance"],
    "heap": ["heap", "priority", "pq"],
    "chaining": ["chain", "bucket"],
    "linear": ["linear", "probe", "lazy"],
    "quadratic": ["quadratic", "load"],
    "double": ["double", "hash2", "vault"],
    "graph": ["graph", "adj", "vertex", "edge", "bfs", "dfs"],
    "backtracking": ["queen", "maze", "subset", "permut", "backtrack", "lock", "relay", "rescue"],
    "sorting": ["sort", "merge", "quick", "radix", "kth", "pivot", "partition"],
    "lab11": ["lab11", "task", "campus", "pipeline", "factory", "delivery", "fibre", "fiber"],
}

# Default values for the shared placeholders.
DEFAULTS = {
    "T": "node",             # struct name for BST / AVL
    "E": "int",              # element type being stored / sorted
    "KT": "int",             # type of the key used for searching
    "_struct": False,        # True when E is a struct/class
    "_dir": "asc",           # asc / desc for the main key
    "_keys": [],             # [(member, asc/desc), ...] for structs
    "_show": None,           # string member printed with each record
    "RADIX_DESC": "false",   # radix sort: collect box 9 first?
    "cmp": ">",              # heap comparison: ">" max-heap, "<" min-heap
    "Mode": "Max",           # used in heap default names: extractMax / extractMin
    "best": "largest",       # heap variable name: largest / smallest
}


# =====================================================================
#  2. THE SNIPPET LIBRARY
#     ${T} = struct name, ${fn} = function name, other ${...} = parameters
# =====================================================================

# ---------------------------------------------------------------- BST
add("bst.struct", """
struct ${T} {
    ${E} data;
    ${T}* left;
    ${T}* right;
};""", desc="node struct (data, left, right)")

add("bst.insert", """
${T}* ${fn}(${T}* ${root}, ${E} ${key}) {
    if (${root} == NULL) {                        // empty spot: make the node here
        ${T}* temp = new ${T};
        temp->data = ${key};
        temp->left = NULL;
        temp->right = NULL;
        return temp;
    }
    if (KEY_OF(${key}) < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else if (KEY_OF(${key}) > KEY_OF(${root}->data)) ${root}->right = ${fn}(${root}->right, ${key});
    return ${root};                               // duplicates are ignored
}""", params=("root", "key"), deps=("bst.struct",),
    aliases=("add", "insertnode"), desc="insert, returns the (new) root")

add("bst.search", """
bool ${fn}(${T}* ${root}, ${KT} ${key}) {
    if (${root} == NULL) return false;            // fell off the tree
    if (${key} == KEY_OF(${root}->data)) return true;
    if (${key} < KEY_OF(${root}->data)) return ${fn}(${root}->left, ${key});
    return ${fn}(${root}->right, ${key});
}""", params=("root", "key"), deps=("bst.struct",),
    aliases=("find", "contains", "exists"), desc="true if key is in the tree")

add("bst.findMin", """
${T}* ${fn}(${T}* ${root}) {
    while (${root}->left != NULL) ${root} = ${root}->left;   // smallest = furthest left
    return ${root};
}""", params=("root",), deps=("bst.struct",),
    aliases=("min", "minvaluenode", "minimum", "successor"), desc="leftmost node")

add("bst.findMax", """
${T}* ${fn}(${T}* ${root}) {
    while (${root}->right != NULL) ${root} = ${root}->right; // largest = furthest right
    return ${root};
}""", params=("root",), deps=("bst.struct",),
    aliases=("max", "maxvaluenode", "maximum"), desc="rightmost node")

add("bst.deleteNode", """
${T}* ${fn}(${T}* ${root}, ${KT} ${key}) {
    if (${root} == NULL) return NULL;             // key not found
    if (${key} < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else if (${key} > KEY_OF(${root}->data)) ${root}->right = ${fn}(${root}->right, ${key});
    else {
        if (${root}->left == NULL || ${root}->right == NULL) {   // 0 or 1 child
            ${T}* child = (${root}->left != NULL) ? ${root}->left : ${root}->right;
            delete ${root};
            return child;                         // NULL if it was a leaf
        }
        ${T}* succ = findMin(${root}->right);     // 2 children: inorder successor
        ${root}->data = succ->data;
        ${root}->right = ${fn}(${root}->right, KEY_OF(succ->data));
    }
    return ${root};
}""", params=("root", "key"), deps=("bst.struct", "bst.findMin"),
    aliases=("delete", "remove", "deletekey", "erase"), desc="delete (3 cases)")

add("bst.inorder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${fn}(${root}->left);
    cout << SHOW_OF(${root}->data) << " ";
    ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",),
    aliases=("printinorder", "inorderprint"), desc="left, root, right (sorted)")

add("bst.preorder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    cout << SHOW_OF(${root}->data) << " ";
    ${fn}(${root}->left);
    ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",),
    aliases=("printpreorder",), desc="root, left, right")

add("bst.postorder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${fn}(${root}->left);
    ${fn}(${root}->right);
    cout << SHOW_OF(${root}->data) << " ";
}""", params=("root",), deps=("bst.struct",),
    aliases=("printpostorder",), desc="left, right, root")

add("bst.height", """
int ${fn}(${T}* ${root}) {
    if (${root} == NULL) return 0;
    return 1 + max(${fn}(${root}->left), ${fn}(${root}->right));
}""", params=("root",), deps=("bst.struct",),
    aliases=("getheight", "treeheight", "depth"), desc="levels in the tree")

add("bst.countNodes", """
int ${fn}(${T}* ${root}) {
    if (${root} == NULL) return 0;
    return 1 + ${fn}(${root}->left) + ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",),
    aliases=("count", "size", "countnode", "totalnodes"), desc="number of nodes")

add("bst.countLeaves", """
int ${fn}(${T}* ${root}) {
    if (${root} == NULL) return 0;                // NULL check FIRST
    if (${root}->left == NULL && ${root}->right == NULL) return 1;
    return ${fn}(${root}->left) + ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",),
    aliases=("leaves", "countleaf", "leafcount"), desc="nodes with no children")

add("bst.listNode", """
struct ListNode {
    int data;
    ListNode* next;
};
ListNode* listHead = NULL;
ListNode* listTail = NULL;

void appendToList(int value) {                    // add at the END (keeps order)
    ListNode* n = new ListNode;
    n->data = value;
    n->next = NULL;
    if (listHead == NULL) { listHead = n; listTail = n; }
    else { listTail->next = n; listTail = n; }
}""", desc="linked list used by balanceExistingBST")

add("bst.inorderToList", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${fn}(${root}->left);
    appendToList(${root}->data);                  // inorder gives sorted order
    ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct", "bst.listNode"),
    desc="inorder traversal into the linked list")

add("bst.buildBalancedTree", """
${T}* ${fn}(ListNode* ${start}, int ${n}) {
    if (${n} <= 0) return NULL;
    int mid = ${n} / 2;
    ListNode* curr = ${start};
    for (int i = 0; i < mid; i++) curr = curr->next;          // walk to the middle

    ${T}* root = new ${T};
    root->data = curr->data;                                  // middle = root
    root->left = ${fn}(${start}, mid);                        // first half
    root->right = ${fn}(curr->next, ${n} - mid - 1);          // second half
    return root;
}""", params=("start", "n"), deps=("bst.struct", "bst.listNode"),
    aliases=("buildbalanced", "sortedlisttobst"), desc="middle of the list = root")

add("bst.balanceExistingBST", """
${T}* ${fn}(${T}* ${root}) {
    listHead = NULL;
    listTail = NULL;
    inorderToList(${root});                                   // step 1
    int count = 0;
    for (ListNode* c = listHead; c != NULL; c = c->next) count++;
    return buildBalancedTree(listHead, count);                // step 2
}""", params=("root",), deps=("bst.struct", "bst.inorderToList", "bst.buildBalancedTree"),
    aliases=("balancebst", "rebalance", "balancetree"), desc="skewed BST -> balanced BST")

# ---------------------------------------------------------------- AVL
add("avl.struct", """
struct ${T} {
    ${E} data;
    int height;
    ${T}* left;
    ${T}* right;
};""", desc="node struct with height")

add("avl.height", """
int ${fn}(${T}* ${n}) {
    if (${n} == NULL) return 0;
    return ${n}->height;
}""", params=("n",), deps=("avl.struct",), aliases=("getheight",),
    desc="stored height (NULL = 0)")

add("avl.updateHeight", """
void ${fn}(${T}* ${n}) {
    ${n}->height = 1 + max(height(${n}->left), height(${n}->right));
}""", params=("n",), deps=("avl.struct", "avl.height"), aliases=("update",),
    desc="recompute a node's height")

add("avl.getBalance", """
int ${fn}(${T}* ${n}) {
    if (${n} == NULL) return 0;
    return height(${n}->left) - height(${n}->right);   // > 1 left-heavy, < -1 right-heavy
}""", params=("n",), deps=("avl.struct", "avl.height"),
    aliases=("balance", "balancefactor", "getbalancefactor", "bf"), desc="left height - right height")

add("avl.rightRotate", """
${T}* ${fn}(${T}* ${y}) {
    ${T}* x = ${y}->left;
    ${T}* T2 = x->right;
    x->right = ${y};
    ${y}->left = T2;
    updateHeight(${y});                           // lower node first
    updateHeight(x);
    return x;                                     // new root
}""", params=("y",), deps=("avl.struct", "avl.updateHeight"),
    aliases=("rotateright", "rightrotation", "rr"), desc="fixes left-heavy (LL)")

add("avl.leftRotate", """
${T}* ${fn}(${T}* ${x}) {
    ${T}* y = ${x}->right;
    ${T}* T2 = y->left;
    y->left = ${x};
    ${x}->right = T2;
    updateHeight(${x});                           // lower node first
    updateHeight(y);
    return y;                                     // new root
}""", params=("x",), deps=("avl.struct", "avl.updateHeight"),
    aliases=("rotateleft", "leftrotation", "lr"), desc="fixes right-heavy (RR)")

add("avl.insert", """
${T}* ${fn}(${T}* ${root}, ${E} ${key}) {
    // 1. normal BST insert
    if (${root} == NULL) {
        ${T}* temp = new ${T};
        temp->data = ${key};
        temp->height = 1;
        temp->left = NULL;
        temp->right = NULL;
        return temp;
    }
    if (KEY_OF(${key}) < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else if (KEY_OF(${key}) > KEY_OF(${root}->data)) ${root}->right = ${fn}(${root}->right, ${key});
    else return ${root};                          // no duplicates

    // 2. update height, get balance
    updateHeight(${root});
    int bal = getBalance(${root});

    // 3. four cases (decided by comparing the KEY with the child)
    if (bal > 1 && KEY_OF(${key}) < KEY_OF(${root}->left->data))            // LL
        return rightRotate(${root});
    if (bal < -1 && KEY_OF(${key}) > KEY_OF(${root}->right->data))          // RR
        return leftRotate(${root});
    if (bal > 1 && KEY_OF(${key}) > KEY_OF(${root}->left->data)) {          // LR
        ${root}->left = leftRotate(${root}->left);
        return rightRotate(${root});
    }
    if (bal < -1 && KEY_OF(${key}) < KEY_OF(${root}->right->data)) {        // RL
        ${root}->right = rightRotate(${root}->right);
        return leftRotate(${root});
    }
    return ${root};
}""", params=("root", "key"),
    deps=("avl.struct", "avl.updateHeight", "avl.getBalance", "avl.rightRotate", "avl.leftRotate"),
    aliases=("add", "insertnode", "avlinsert"), desc="insert + LL/RR/LR/RL")

add("avl.findMin", """
${T}* ${fn}(${T}* ${root}) {
    while (${root}->left != NULL) ${root} = ${root}->left;
    return ${root};
}""", params=("root",), deps=("avl.struct",),
    aliases=("min", "minvaluenode", "successor"), desc="leftmost node")

add("avl.deleteNode", """
${T}* ${fn}(${T}* ${root}, ${KT} ${key}) {
    // 1. standard BST delete
    if (${root} == NULL) return NULL;
    if (${key} < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else if (${key} > KEY_OF(${root}->data)) ${root}->right = ${fn}(${root}->right, ${key});
    else {
        if (${root}->left == NULL || ${root}->right == NULL) {   // 0 or 1 child
            ${T}* child = (${root}->left != NULL) ? ${root}->left : ${root}->right;
            delete ${root};
            return child;
        }
        ${T}* succ = findMin(${root}->right);                   // 2 children
        ${root}->data = succ->data;
        ${root}->right = ${fn}(${root}->right, KEY_OF(succ->data));
    }

    // 2. update height, get balance
    updateHeight(${root});
    int bal = getBalance(${root});

    // 3. four cases (decided by the CHILD's balance)
    if (bal > 1 && getBalance(${root}->left) >= 0)               // LL
        return rightRotate(${root});
    if (bal > 1 && getBalance(${root}->left) < 0) {              // LR
        ${root}->left = leftRotate(${root}->left);
        return rightRotate(${root});
    }
    if (bal < -1 && getBalance(${root}->right) <= 0)             // RR
        return leftRotate(${root});
    if (bal < -1 && getBalance(${root}->right) > 0) {            // RL
        ${root}->right = rightRotate(${root}->right);
        return leftRotate(${root});
    }
    return ${root};
}""", params=("root", "key"),
    deps=("avl.struct", "avl.findMin", "avl.updateHeight", "avl.getBalance",
          "avl.rightRotate", "avl.leftRotate"),
    aliases=("delete", "remove", "deletekey", "avldelete"), desc="delete + LL/LR/RR/RL")

add("avl.preorder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    cout << SHOW_OF(${root}->data) << " ";
    ${fn}(${root}->left);
    ${fn}(${root}->right);
}""", params=("root",), deps=("avl.struct",), aliases=("printpreorder",),
    desc="root, left, right")

add("avl.inorder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${fn}(${root}->left);
    cout << SHOW_OF(${root}->data) << " ";
    ${fn}(${root}->right);
}""", params=("root",), deps=("avl.struct",), aliases=("printinorder",),
    desc="left, root, right")

add("avl.printLevelOrder", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) { cout << "Tree is empty" << endl; return; }
    Queue q;
    q.enqueue(${root});
    int level = 0;
    while (!q.isEmpty()) {
        int levelSize = q.size();                 // queue holds exactly one level
        cout << "Level " << level << ": ";
        for (int i = 0; i < levelSize; i++) {
            ${T}* curr = q.dequeue();
            cout << SHOW_OF(curr->data) << "(bf=" << getBalance(curr) << ") ";
            if (curr->left != NULL) q.enqueue(curr->left);
            if (curr->right != NULL) q.enqueue(curr->right);
        }
        cout << endl;
        level++;
    }
}""", params=("root",), deps=("avl.struct", "avl.queue", "avl.getBalance"),
    aliases=("levelorder", "breadthfirst", "printlevel", "levelordertraversal"),
    desc="level by level with balance factors, uses the Queue class")

# ---------------------------------------------------------------- HEAP
# ${cmp} is ">" for a max-heap and "<" for a min-heap (--min, or a name with "min")
add("heap.setup", """
const int HEAP_MAX = 100;
${E} heap[HEAP_MAX];
int heapSize = 0;                                 // NOT "size": clashes with std::size

void swapIdx(int i, int j) {
    ${E} temp = heap[i];
    heap[i] = heap[j];
    heap[j] = temp;
}""", desc="heap array, heapSize and swap")

add("heap.heapifyUp", """
void ${fn}(int ${i}) {
    if (${i} == 0) return;                        // reached the root
    int p = (${i} - 1) / 2;                       // parent index
    if (BEFORE(heap[${i}], heap[p])) {
        swapIdx(${i}, p);
        ${fn}(p);
    }
}""", params=("i",), deps=("heap.setup",),
    aliases=("siftup", "bubbleup", "percolateup", "minheapifyup", "maxheapifyup"),
    desc="move a new value up")

add("heap.heapifyDown", """
void ${fn}(int ${i}) {
    int ${best} = ${i};
    int l = 2 * ${i} + 1;                         // left child
    int r = 2 * ${i} + 2;                         // right child
    if (l < heapSize && BEFORE(heap[l], heap[${best}])) ${best} = l;
    if (r < heapSize && BEFORE(heap[r], heap[${best}])) ${best} = r;
    if (${best} != ${i}) {
        swapIdx(${i}, ${best});
        ${fn}(${best});
    }
}""", params=("i",), deps=("heap.setup",),
    aliases=("heapify", "siftdown", "bubbledown", "percolatedown", "maxheapify", "minheapify"),
    desc="the 'heapify' function")

add("heap.insert", """
void ${fn}(${E} ${value}) {
    if (heapSize == HEAP_MAX) { cout << "Heap full" << endl; return; }
    heap[heapSize] = ${value};                    // add at the end
    heapSize++;
    heapifyUp(heapSize - 1);                      // size already grew, so -1
}""", params=("value",), deps=("heap.setup", "heap.heapifyUp"),
    aliases=("push", "add", "enqueue", "insertmax", "insertmin"), desc="add at end, move up")

add("heap.extract", """
${E} ${fn}() {
    if (heapSize == 0) { cout << "Heap empty" << endl; return ${E}(); }
    ${E} top = heap[0];                           // the max (or min) is the root
    heap[0] = heap[heapSize - 1];                 // last element to the root
    heapSize--;
    heapifyDown(0);
    return top;
}""", deps=("heap.setup", "heap.heapifyDown"), default_fn="extract${Mode}",
    aliases=("extractmax", "extractmin", "pop", "dequeue", "deletemax", "deletemin", "remove"),
    desc="remove the root")

add("heap.peek", """
${E} ${fn}() {
    return heap[0];                               // max (or min) is always at index 0
}""", deps=("heap.setup",), aliases=("top", "getmax", "getmin", "front"),
    desc="look at the root")

add("heap.buildHeap", """
void ${fn}(${E} ${arr}[], int ${n}) {
    for (int i = 0; i < ${n}; i++) heap[i] = ${arr}[i];
    heapSize = ${n};
    for (int i = ${n} / 2 - 1; i >= 0; i--) {     // last non-leaf back to the root
        heapifyDown(i);
    }
}""", params=("arr", "n"), deps=("heap.setup", "heap.heapifyDown"),
    aliases=("build", "makeheap", "heapifyarray", "buildmaxheap", "buildminheap"),
    desc="unsorted array -> heap in O(n)")

add("heap.heapSort", """
void ${fn}(${E} ${arr}[], int ${n}) {
    buildHeap(${arr}, ${n});
    for (int i = 0; i < ${n}; i++) ${arr}[i] = extract${Mode}();   // root out, one by one
}""", params=("arr", "n"), deps=("heap.setup", "heap.buildHeap", "heap.extract"),
    aliases=("sort",), desc="max-heap: descending, min-heap: ascending")

add("heap.display", """
void ${fn}() {
    for (int i = 0; i < heapSize; i++) cout << SHOW_OF(heap[i]) << " ";
    cout << endl;
}""", deps=("heap.setup",), aliases=("print", "show"), desc="print the array")

# ---------------------------------------------------------------- HASHING: CHAINING
add("chaining.setup", """
const int TABLE_SIZE = 10;

struct ChainNode {
    int key;
    int count;
    ChainNode* next;
};

ChainNode* table[TABLE_SIZE];                     // globals start as NULL""",
    desc="buckets = heads of linked lists")

add("chaining.hashFunction", """
int ${fn}(int ${key}) {
    return ${key} % TABLE_SIZE;
}""", params=("key",), deps=("chaining.setup",), aliases=("hash", "h", "gethash"),
    desc="key % TABLE_SIZE")

add("chaining.insert", """
void ${fn}(int ${key}) {
    int index = hashFunction(${key});
    for (ChainNode* curr = table[index]; curr != NULL; curr = curr->next) {
        if (curr->key == ${key}) {                // already there: count it
            curr->count++;
            return;
        }
    }
    ChainNode* temp = new ChainNode;              // new: add at the head
    temp->key = ${key};
    temp->count = 1;
    temp->next = table[index];
    table[index] = temp;
}""", params=("key",), deps=("chaining.setup", "chaining.hashFunction"),
    aliases=("add", "insertkey", "inserttag"), desc="count++ or new node at head")

add("chaining.search", """
int ${fn}(int ${key}) {
    int index = hashFunction(${key});
    for (ChainNode* curr = table[index]; curr != NULL; curr = curr->next) {
        if (curr->key == ${key}) return curr->count;
    }
    return 0;                                     // not found
}""", params=("key",), deps=("chaining.setup", "chaining.hashFunction"),
    aliases=("find", "searchkey", "getcount"), desc="returns count, 0 if missing")

add("chaining.remove", """
void ${fn}(int ${key}) {
    int index = hashFunction(${key});
    ChainNode* curr = table[index];
    ChainNode* prev = NULL;
    while (curr != NULL) {
        if (curr->key == ${key}) {
            if (prev == NULL) table[index] = curr->next;   // removing the head
            else prev->next = curr->next;                  // middle or end
            delete curr;
            return;
        }
        prev = curr;
        curr = curr->next;
    }
    cout << ${key} << " not found" << endl;
}""", params=("key",), deps=("chaining.setup", "chaining.hashFunction"),
    aliases=("delete", "deletekey", "removetag", "erase"), desc="prev / curr unlink")

add("chaining.longestChain", """
void ${fn}() {
    int maxLength = 0, maxIndex = -1;
    for (int i = 0; i < TABLE_SIZE; i++) {
        int length = 0;
        for (ChainNode* curr = table[i]; curr != NULL; curr = curr->next) length++;
        if (length > maxLength) { maxLength = length; maxIndex = i; }
    }
    cout << "Longest chain: index " << maxIndex << ", length " << maxLength << endl;
    if (maxLength > 5) cout << "System Overload!" << endl;
}""", deps=("chaining.setup",), aliases=("longest", "maxchain"), desc="+ overload warning")

add("chaining.display", """
void ${fn}() {
    for (int i = 0; i < TABLE_SIZE; i++) {
        cout << "[" << i << "] ";
        for (ChainNode* curr = table[i]; curr != NULL; curr = curr->next)
            cout << curr->key << "(" << curr->count << ") -> ";
        cout << "NULL" << endl;
    }
}""", deps=("chaining.setup",), aliases=("print", "show"), desc="print every chain")

# ---------------------------------------------------------------- HASHING: LINEAR PROBING
add("linear.setup", """
const int TABLE_SIZE = 10;
const int EMPTY = 0;
const int OCCUPIED = 1;
const int DELETED = 2;

struct Slot {
    int key;
    int status;
};

Slot table[TABLE_SIZE];                           // globals start as 0 = EMPTY""",
    desc="slots with EMPTY / OCCUPIED / DELETED")

add("linear.insert", """
void ${fn}(int ${key}) {
    int index = ${key} % TABLE_SIZE;
    int probes = 0;
    while (table[index].status == OCCUPIED) {     // EMPTY or DELETED can be used
        index = (index + 1) % TABLE_SIZE;         // next slot, wrap around
        probes++;
        if (probes == TABLE_SIZE) {
            cout << "Table full, cannot insert " << ${key} << endl;
            return;
        }
    }
    table[index].key = ${key};
    table[index].status = OCCUPIED;
    cout << ${key} << " -> slot " << index << " (probes: " << probes << ")" << endl;
}""", params=("key",), deps=("linear.setup",),
    aliases=("add", "insertkey", "insertpackage"), desc="(index + 1) % size")

add("linear.search", """
int ${fn}(int ${key}) {
    int index = ${key} % TABLE_SIZE;
    int count = 0;
    while (table[index].status != EMPTY) {        // EMPTY = stop, not here
        if (table[index].status == OCCUPIED && table[index].key == ${key})
            return index;
        index = (index + 1) % TABLE_SIZE;         // DELETED: keep going
        count++;
        if (count == TABLE_SIZE) return -1;
    }
    return -1;
}""", params=("key",), deps=("linear.setup",),
    aliases=("find", "searchkey", "searchpackage"), desc="index or -1, skips DELETED")

add("linear.deleteKey", """
void ${fn}(int ${key}) {
    int index = search(${key});
    if (index == -1) {
        cout << ${key} << " not found" << endl;
        return;
    }
    table[index].status = DELETED;                // lazy deletion (ONE =)
}""", params=("key",), deps=("linear.setup", "linear.search"),
    aliases=("delete", "remove", "deletepackage", "lazydelete"), desc="mark DELETED")

add("linear.display", """
void ${fn}() {
    for (int i = 0; i < TABLE_SIZE; i++) {
        cout << "Slot " << i << ": ";
        if (table[i].status == EMPTY) cout << "EMPTY";
        else if (table[i].status == DELETED) cout << "DELETED";
        else cout << table[i].key;
        cout << endl;
    }
}""", deps=("linear.setup",), aliases=("print", "show"), desc="print every slot")

# ---------------------------------------------------------------- HASHING: QUADRATIC PROBING
add("quadratic.setup", """
const int TABLE_SIZE = 11;                        // PRIME, so jumps reach every slot
const int EMPTY = 0;
const int OCCUPIED = 1;

struct Slot {
    int key;
    int status;
};

Slot table[TABLE_SIZE];
int occupiedCount = 0;""", desc="prime-size table + occupied counter")

add("quadratic.loadFactor", """
double ${fn}() {
    return (double)occupiedCount / TABLE_SIZE;    // (double) or you get 0
}""", deps=("quadratic.setup",), aliases=("load", "getloadfactor", "lf"),
    desc="occupied / total")

add("quadratic.insert", """
void ${fn}(int ${key}) {
    if (loadFactor() > 0.5) {
        cout << "Blocked! Load factor " << loadFactor() << ". Rehash needed." << endl;
        return;
    }
    int home = ${key} % TABLE_SIZE;
    int index = home;
    int j = 0;
    while (table[index].status == OCCUPIED) {
        j++;
        index = (home + j * j) % TABLE_SIZE;      // HOME + j*j, not index + j*j
        if (j == TABLE_SIZE) { cout << "No slot for " << ${key} << endl; return; }
    }
    table[index].key = ${key};
    table[index].status = OCCUPIED;
    occupiedCount++;
    cout << ${key} << " -> slot " << index << " (probes: " << j << ")" << endl;
}""", params=("key",), deps=("quadratic.setup", "quadratic.loadFactor"),
    aliases=("add", "insertkey", "bookseat"), desc="(home + j*j) % size")

add("quadratic.search", """
int ${fn}(int ${key}) {
    int home = ${key} % TABLE_SIZE;
    int index = home;
    int j = 0;
    while (table[index].status != EMPTY) {
        if (table[index].status == OCCUPIED && table[index].key == ${key}) return index;
        j++;
        index = (home + j * j) % TABLE_SIZE;
        if (j == TABLE_SIZE) return -1;
    }
    return -1;
}""", params=("key",), deps=("quadratic.setup",), aliases=("find", "searchkey"),
    desc="same jumps as insert")

# ---------------------------------------------------------------- HASHING: DOUBLE HASHING
add("double.setup", """
const int TABLE_SIZE = 10;
const int PRIME = 7;                              // prime smaller than TABLE_SIZE
const int EMPTY = 0;
const int OCCUPIED = 1;

struct Slot {
    int key;
    int status;
};

Slot table[TABLE_SIZE];""", desc="table + PRIME for hash2")

add("double.hash1", """
int ${fn}(int ${key}) {
    return ${key} % TABLE_SIZE;                   // home slot
}""", params=("key",), deps=("double.setup",), aliases=("h1",), desc="key % size")

add("double.hash2", """
int ${fn}(int ${key}) {
    return PRIME - (${key} % PRIME);              // step size, never 0
}""", params=("key",), deps=("double.setup",), aliases=("h2", "stepsize"),
    desc="PRIME - key % PRIME")

add("double.insert", """
void ${fn}(int ${key}) {
    int h1 = hash1(${key});
    int h2 = hash2(${key});
    int index = h1;
    int j = 0;
    while (table[index].status == OCCUPIED) {
        j++;
        index = (h1 + j * h2) % TABLE_SIZE;
        if (j == TABLE_SIZE) {                    // checked TABLE_SIZE slots: stop
            cout << "Vault Full! Could not store " << ${key} << endl;
            return;
        }
    }
    table[index].key = ${key};
    table[index].status = OCCUPIED;
    cout << ${key} << " -> slot " << index << " (step " << h2 << ", probes " << j << ")" << endl;
}""", params=("key",), deps=("double.setup", "double.hash1", "double.hash2"),
    aliases=("add", "insertkey", "insertcode"), desc="(h1 + j*h2) % size")

add("double.search", """
int ${fn}(int ${key}) {
    int h1 = hash1(${key}), h2 = hash2(${key});
    int index = h1, j = 0;
    while (table[index].status != EMPTY) {
        if (table[index].status == OCCUPIED && table[index].key == ${key}) return index;
        j++;
        index = (h1 + j * h2) % TABLE_SIZE;
        if (j == TABLE_SIZE) return -1;
    }
    return -1;
}""", params=("key",), deps=("double.setup", "double.hash1", "double.hash2"),
    aliases=("find", "searchkey", "searchcode"), desc="same jumps as insert")

# ---------------------------------------------------------------- GRAPHS (adjacency matrix)
add("graph.setup", """
const int MAX = 20;
const int INF = 1000000000;
int V = 0;                                        // number of vertices (set in main)
bool directed = false;                            // true = one-way edges
int adj[MAX][MAX];                                // adj[u][v] = weight, 0 = no edge
bool visited[MAX];                                // used by dfs""",
    desc="matrix, V, INF, visited[]")

add("graph.addEdge", """
void ${fn}(int ${u}, int ${v}, int ${w}) {
    adj[${u}][${v}] = ${w};
    if (!directed) adj[${v}][${u}] = ${w};        // undirected: both ways
}""", params=("u", "v", "w"), deps=("graph.setup",),
    aliases=("add", "addroad", "addwalkway", "connect", "insertedge"),
    desc="set weight (use 1 if unweighted)")

add("graph.removeEdge", """
void ${fn}(int ${u}, int ${v}) {
    adj[${u}][${v}] = 0;
    if (!directed) adj[${v}][${u}] = 0;
}""", params=("u", "v"), deps=("graph.setup",),
    aliases=("remove", "closewalkway", "deleteedge", "block"), desc="set to 0")

add("graph.degree", """
int ${fn}(int ${u}) {
    int count = 0;
    for (int v = 0; v < V; v++)
        if (adj[${u}][v] != 0) count++;
    return count;
}""", params=("u",), deps=("graph.setup",), aliases=("outdegree", "getdegree"),
    desc="number of neighbours")

add("graph.display", """
void ${fn}() {
    for (int i = 0; i < V; i++) {
        for (int j = 0; j < V; j++) cout << adj[i][j] << " ";
        cout << endl;
    }
}""", deps=("graph.setup",), aliases=("print", "show", "printmatrix", "showmap"),
    desc="print the matrix")

add("graph.bfs", """
void ${fn}(int ${s}) {
    int q[MAX], front = 0, rear = 0;              // array queue
    bool seen[MAX] = {false};
    seen[${s}] = true;                            // mark when ADDING
    q[rear++] = ${s};
    while (front < rear) {
        int u = q[front++];
        cout << u << " ";
        for (int v = 0; v < V; v++) {
            if (adj[u][v] != 0 && !seen[v]) {
                seen[v] = true;
                q[rear++] = v;
            }
        }
    }
    cout << endl;
}""", params=("s",), deps=("graph.setup",),
    aliases=("breadthfirst", "breadthfirstsearch", "bfstraversal"), desc="queue, level by level")

add("graph.dfs", """
void ${fn}(int ${s}) {
    visited[${s}] = true;
    cout << ${s} << " ";
    for (int nb = 0; nb < V; nb++)
        if (adj[${s}][nb] != 0 && !visited[nb]) ${fn}(nb);
}""", params=("s",), deps=("graph.setup",),
    aliases=("depthfirst", "depthfirstsearch", "dfstraversal"),
    desc="recursion (clear visited[] before calling)")

add("graph.printPath", """
void ${fn}(int ${parent}[], int ${v}) {
    if (${parent}[${v}] == -1) {                  // reached the start
        cout << ${v};
        return;
    }
    ${fn}(${parent}, ${parent}[${v}]);            // print the earlier part first
    cout << " -> " << ${v};
}""", params=("parent", "v"), deps=("graph.setup",), aliases=("printroute", "path"),
    desc="follow parent[] back (recursion)")

add("graph.shortestPath", """
void ${fn}(int ${src}, int ${dest}) {
    int dist[MAX], parent[MAX];
    for (int i = 0; i < V; i++) { dist[i] = -1; parent[i] = -1; }
    int q[MAX], front = 0, rear = 0;
    dist[${src}] = 0;
    q[rear++] = ${src};
    while (front < rear) {
        int u = q[front++];
        for (int v = 0; v < V; v++) {
            if (adj[u][v] != 0 && dist[v] == -1) {   // dist = -1 means not visited
                dist[v] = dist[u] + 1;
                parent[v] = u;                      // remember how we got here
                q[rear++] = v;
            }
        }
    }
    if (dist[${dest}] == -1) { cout << "No path" << endl; return; }
    printPath(parent, ${dest});
    cout << "  (" << dist[${dest}] << " edges)" << endl;
}""", params=("src", "dest"), deps=("graph.setup", "graph.printPath"),
    aliases=("findroute", "bfspath", "shortestpathbfs", "route"),
    desc="BFS + parent[], fewest edges")

add("graph.dijkstra", """
void ${fn}(int ${src}) {
    int dist[MAX], parent[MAX];
    bool done[MAX];
    for (int i = 0; i < V; i++) { dist[i] = INF; parent[i] = -1; done[i] = false; }
    dist[${src}] = 0;
    for (int k = 0; k < V; k++) {
        int u = -1;                                         // 1. PICK the smallest
        for (int i = 0; i < V; i++)
            if (!done[i] && (u == -1 || dist[i] < dist[u])) u = i;
        if (dist[u] == INF) break;                          // rest unreachable
        done[u] = true;                                     // 2. MARK it
        for (int v = 0; v < V; v++) {                       // 3. RELAX neighbours
            if (adj[u][v] != 0 && !done[v] && dist[u] + adj[u][v] < dist[v]) {
                dist[v] = dist[u] + adj[u][v];
                parent[v] = u;
            }
        }
    }
    for (int v = 0; v < V; v++) {
        cout << ${src} << " to " << v << ": ";
        if (dist[v] == INF) { cout << "unreachable" << endl; continue; }
        cout << dist[v] << "   path: ";
        printPath(parent, v);
        cout << endl;
    }
}""", params=("src",), deps=("graph.setup", "graph.printPath"),
    aliases=("shortestpathweighted", "fastestroute", "dijkstras"), desc="pick, mark, relax")

add("graph.prim", """
void ${fn}() {
    int key[MAX], parent[MAX];
    bool inMST[MAX];
    for (int i = 0; i < V; i++) { key[i] = INF; parent[i] = -1; inMST[i] = false; }
    key[0] = 0;
    int total = 0;
    for (int k = 0; k < V; k++) {
        int u = -1;                                         // cheapest not in tree
        for (int i = 0; i < V; i++)
            if (!inMST[i] && (u == -1 || key[i] < key[u])) u = i;
        if (key[u] == INF) { cout << "Graph not connected" << endl; return; }
        inMST[u] = true;
        total += key[u];
        if (parent[u] != -1) cout << parent[u] << " - " << u << " (" << key[u] << ")" << endl;
        for (int v = 0; v < V; v++)                         // ONE edge, not the total
            if (adj[u][v] != 0 && !inMST[v] && adj[u][v] < key[v]) {
                key[v] = adj[u][v];
                parent[v] = u;
            }
    }
    cout << "MST total: " << total << endl;
}""", deps=("graph.setup",), aliases=("primmst", "prims", "mstprim"),
    desc="minimum spanning tree (grow a tree)")

add("graph.findSet", """
int ufParent[MAX];

int ${fn}(int ${x}) {
    if (ufParent[${x}] == ${x}) return ${x};      // x leads its own group
    return ${fn}(ufParent[${x}]);
}""", params=("x",), deps=("graph.setup",), aliases=("find", "findparent", "root"),
    desc="union-find root")

add("graph.kruskal", """
struct Edge {
    int u, v, w;
};

void ${fn}() {
    Edge e[MAX * MAX];
    int E = 0;
    for (int u = 0; u < V; u++)                   // collect edges from the matrix
        for (int v = u + 1; v < V; v++)
            if (adj[u][v] != 0) { e[E].u = u; e[E].v = v; e[E].w = adj[u][v]; E++; }

    for (int i = 0; i < E - 1; i++)               // sort cheapest first
        for (int j = i + 1; j < E; j++)
            if (e[j].w < e[i].w) { Edge t = e[i]; e[i] = e[j]; e[j] = t; }

    for (int i = 0; i < V; i++) ufParent[i] = i;  // everyone alone

    int total = 0;
    for (int i = 0; i < E; i++) {
        int a = findSet(e[i].u), b = findSet(e[i].v);
        if (a != b) {                             // different groups: no cycle
            ufParent[a] = b;
            total += e[i].w;
            cout << e[i].u << " - " << e[i].v << " (" << e[i].w << ")" << endl;
        }
    }
    cout << "MST total: " << total << endl;
}""", deps=("graph.setup", "graph.findSet"), aliases=("kruskalmst", "kruskals", "mstkruskal"),
    desc="sort edges + union-find")

add("graph.kahn", """
void ${fn}() {
    int indeg[MAX] = {0}, q[MAX], front = 0, rear = 0, count = 0;
    for (int u = 0; u < V; u++)                   // count arrows coming in
        for (int v = 0; v < V; v++)
            if (adj[u][v] != 0) indeg[v]++;
    for (int v = 0; v < V; v++)
        if (indeg[v] == 0) q[rear++] = v;         // nothing needed first
    while (front < rear) {
        int u = q[front++];
        cout << u << " ";
        count++;
        for (int v = 0; v < V; v++)
            if (adj[u][v] != 0) {
                indeg[v]--;
                if (indeg[v] == 0) q[rear++] = v;
            }
    }
    cout << endl;
    if (count < V) cout << "Cycle found: no topological order" << endl;
}""", deps=("graph.setup",),
    aliases=("topologicalsort", "toposort", "topo", "kahns", "topologicalorder"),
    desc="topological sort, detects cycles (set directed = true)")

add("graph.hasCycleUndirected", """
bool cycleUndirectedDFS(int u, int from, bool seen[]) {
    seen[u] = true;
    for (int v = 0; v < V; v++) {
        if (adj[u][v] != 0) {
            if (!seen[v]) {
                if (cycleUndirectedDFS(v, u, seen)) return true;
            } else if (v != from) {
                return true;                      // visited and not my parent
            }
        }
    }
    return false;
}

bool ${fn}() {
    bool seen[MAX] = {false};
    for (int u = 0; u < V; u++)
        if (!seen[u] && cycleUndirectedDFS(u, -1, seen)) return true;
    return false;
}""", deps=("graph.setup",), aliases=("cycleundirected", "detectcycleundirected"),
    desc="DFS + parent rule")

add("graph.hasCycleDirected", """
bool cycleDirectedDFS(int u, int state[]) {
    state[u] = 1;                                 // on the current path
    for (int v = 0; v < V; v++) {
        if (adj[u][v] != 0) {
            if (state[v] == 1) return true;       // back to the path: cycle
            if (state[v] == 0 && cycleDirectedDFS(v, state)) return true;
        }
    }
    state[u] = 2;                                 // finished
    return false;
}

bool ${fn}() {
    int state[MAX] = {0};
    for (int u = 0; u < V; u++)
        if (state[u] == 0 && cycleDirectedDFS(u, state)) return true;
    return false;
}""", deps=("graph.setup",), aliases=("cycledirected", "detectcycledirected"),
    desc="DFS with 3 states (0, 1, 2)")

add("graph.countComponents", """
void markComponent(int u, bool seen[]) {
    seen[u] = true;
    for (int v = 0; v < V; v++)
        if (adj[u][v] != 0 && !seen[v]) markComponent(v, seen);
}

int ${fn}() {
    bool seen[MAX] = {false};
    int count = 0;
    for (int u = 0; u < V; u++)
        if (!seen[u]) { count++; markComponent(u, seen); }
    return count;
}""", deps=("graph.setup",), aliases=("components", "connectedcomponents", "islands"),
    desc="number of separate pieces")

# ---------------------------------------------------------------- BACKTRACKING (recursion only)
add("backtracking.permute", """
void ${fn}(string ${s}, string current, bool used[]) {
    if (current.length() == ${s}.length()) {      // complete
        cout << current << " ";
        return;
    }
    for (int i = 0; i < (int)${s}.length(); i++) {
        if (!used[i]) {
            used[i] = true;                       // choose
            ${fn}(${s}, current + ${s}[i], used);  // explore
            used[i] = false;                      // un-choose
        }
    }
}""", params=("s",), aliases=("permutations", "permutation", "allorders"),
    desc='call with ("ABC", "", usedArray)')

add("backtracking.subsets", """
void ${fn}(int ${arr}[], int ${n}, int index, string current) {
    if (index == ${n}) {                          // decided every element
        cout << "{" << current << "} ";
        return;
    }
    ${fn}(${arr}, ${n}, index + 1, current + char('0' + ${arr}[index]) + " ");  // include
    ${fn}(${arr}, ${n}, index + 1, current);                                     // exclude
}""", params=("arr", "n"), aliases=("powerset", "allsubsets"),
    desc='include / exclude (digits 0-9), call with index 0 and ""')

add("backtracking.subsetSum", """
void ${fn}(int ${arr}[], int ${n}, int index, int sum, int ${target}, string current) {
    if (sum == ${target}) {                       // found one
        cout << "{" << current << "} ";
        return;
    }
    if (index == ${n} || sum > ${target}) return; // nothing left, or prune
    ${fn}(${arr}, ${n}, index + 1, sum + ${arr}[index], ${target},
          current + char('0' + ${arr}[index]) + " ");                 // include
    ${fn}(${arr}, ${n}, index + 1, sum, ${target}, current);           // exclude
}""", params=("arr", "n", "target"), aliases=("subsetsum", "targetsum", "sumsubsets"),
    desc="subsets adding to target (positive digits)")

add("backtracking.nQueens", """
const int N = 4;
int board[N][N] = {0};

bool isSafe(int row, int col) {
    for (int i = 0; i < row; i++)                                   // column above
        if (board[i][col] == 1) return false;
    for (int i = row - 1, j = col - 1; i >= 0 && j >= 0; i--, j--)  // up-left
        if (board[i][j] == 1) return false;
    for (int i = row - 1, j = col + 1; i >= 0 && j < N; i--, j++)   // up-right
        if (board[i][j] == 1) return false;
    return true;
}

void printBoard() {
    for (int i = 0; i < N; i++) {
        for (int j = 0; j < N; j++) cout << (board[i][j] ? "Q " : ". ");
        cout << endl;
    }
    cout << endl;
}

void ${fn}(int ${row}) {
    if (${row} == N) { printBoard(); return; }   // every row has a queen
    for (int col = 0; col < N; col++) {
        if (isSafe(${row}, col)) {
            board[${row}][col] = 1;               // choose
            ${fn}(${row} + 1);                    // explore
            board[${row}][col] = 0;               // un-choose
        }
    }
}""", params=("row",), aliases=("nqueens", "queens", "solvenqueens", "solve"),
    desc="call with 0, prints every solution")

add("backtracking.ratInMaze", """
const int M = 4;
int maze[M][M] = {
    {1, 1, 0, 0},
    {1, 1, 0, 1},
    {0, 1, 1, 0},
    {0, 0, 1, 1}
};
bool mazeVisited[M][M] = {false};

void ${fn}(int ${r}, int ${c}, string path) {
    if (${r} < 0 || ${r} >= M || ${c} < 0 || ${c} >= M) return;   // outside (check FIRST)
    if (maze[${r}][${c}] == 0 || mazeVisited[${r}][${c}]) return;  // wall or visited
    if (${r} == M - 1 && ${c} == M - 1) {                          // reached the exit
        cout << path << endl;
        return;
    }
    mazeVisited[${r}][${c}] = true;                                // choose
    ${fn}(${r} + 1, ${c}, path + "D");                             // explore 4 ways
    ${fn}(${r}, ${c} - 1, path + "L");
    ${fn}(${r}, ${c} + 1, path + "R");
    ${fn}(${r} - 1, ${c}, path + "U");
    mazeVisited[${r}][${c}] = false;                               // un-choose
}""", params=("r", "c"), aliases=("ratmaze", "maze", "solvemaze", "rat"),
    desc='one function, call with (0, 0, "")')



# ---------------------------------------------------------------- BST: LAB 08 TASKS
add("bst.makeNode", """
${T}* ${fn}(${E} ${key}) {
    ${T}* temp = new ${T};
    temp->data = ${key};
    temp->left = NULL;
    temp->right = NULL;
    return temp;
}""", params=("key",), deps=("bst.struct",), aliases=("newnode", "createnode"),
    desc="allocate one node")

add("bst.insertUnique", """
${T}* ${fn}(${T}* ${root}, ${E} ${key}) {
    if (${root} == NULL) return makeNode(${key});
    if (KEY_OF(${key}) == KEY_OF(${root}->data)) cout << "Already issued: " << SHOW_OF(${key}) << endl;
    else if (KEY_OF(${key}) < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else ${root}->right = ${fn}(${root}->right, ${key});
    return ${root};
}""", params=("root", "key"), deps=("bst.struct", "bst.makeNode"),
    aliases=("insertnoduplicate", "issuetoken", "inserttoken", "addunique"),
    desc="insert, prints 'Already issued: x' for repeats (Lab 08 T1)")

add("bst.sameTree", """
bool ${fn}(${T}* ${a}, ${T}* ${b}) {
    if (${a} == NULL && ${b} == NULL) return true;
    if (${a} == NULL || ${b} == NULL) return false;
    return ${a}->data == ${b}->data && ${fn}(${a}->left, ${b}->left)
        && ${fn}(${a}->right, ${b}->right);
}""", params=("a", "b"), deps=("bst.struct",),
    aliases=("identical", "issametree", "comparetrees", "backupsafe"),
    desc="same shape AND same values")

add("bst.sameShape", """
bool ${fn}(${T}* ${a}, ${T}* ${b}) {
    if (${a} == NULL && ${b} == NULL) return true;
    if (${a} == NULL || ${b} == NULL) return false;
    return ${fn}(${a}->left, ${b}->left) && ${fn}(${a}->right, ${b}->right);
}""", params=("a", "b"), deps=("bst.struct",), aliases=("issameshape", "similar"),
    desc="same shape, values ignored")

add("bst.inorderToArray", """
void ${fn}(${T}* ${root}, int ${arr}[], int& ${n}) {
    if (${root} == NULL) return;
    ${fn}(${root}->left, ${arr}, ${n});
    ${arr}[${n}++] = ${root}->data;
    ${fn}(${root}->right, ${arr}, ${n});
}""", params=("root", "arr", "n"), deps=("bst.struct",),
    aliases=("storeinorder", "callinglist", "sortedlist"), desc="sorted values into an array")

add("bst.preorderToArray", """
void ${fn}(${T}* ${root}, int ${arr}[], int& ${n}) {
    if (${root} == NULL) return;
    ${arr}[${n}++] = ${root}->data;
    ${fn}(${root}->left, ${arr}, ${n});
    ${fn}(${root}->right, ${arr}, ${n});
}""", params=("root", "arr", "n"), deps=("bst.struct",),
    aliases=("storepreorder", "backuplist", "serialize"),
    desc="preorder = backup list that rebuilds the same shape")

add("bst.heightEdges", """
int ${fn}(${T}* ${root}) {
    if (${root} == NULL) return -1;
    return 1 + max(${fn}(${root}->left), ${fn}(${root}->right));
}""", params=("root",), deps=("bst.struct",), aliases=("heightinedges", "edgeheight"),
    desc="height counted in edges (single node = 0)")

add("bst.seatFinder", """
void ${fn}(${T}* ${root}, int ${key}) {
    int compared = 0;
    bool hasSmaller = false, hasBigger = false;
    int smaller = 0, bigger = 0;
    ${T}* curr = ${root};
    while (curr != NULL) {
        compared++;
        if (${key} == curr->data) {
            cout << ${key} << ": Found, " << compared << " compared." << endl;
            return;
        }
        if (${key} < curr->data) {
            bigger = curr->data;          // went left: this node is bigger than key
            hasBigger = true;
            curr = curr->left;
        } else {
            smaller = curr->data;         // went right: this node is smaller than key
            hasSmaller = true;
            curr = curr->right;
        }
    }
    cout << ${key} << ": Not found, " << compared << " compared, smaller ";
    if (hasSmaller) cout << smaller; else cout << "None";
    cout << ", bigger ";
    if (hasBigger) cout << bigger; else cout << "None";
    cout << "." << endl;
}""", params=("root", "key"), deps=("bst.struct",),
    aliases=("searchreport", "findnearest", "floorceil", "nearest", "searchcount", "rollfinder"),
    desc="one walk: found?, nodes compared, nearest smaller/bigger (Lab 08 T2)")

add("bst.deleteReport", """
int removedNone = 0, removedOne = 0, removedTwo = 0;

${T}* ${fn}(${T}* ${root}, ${KT} ${key}) {
    if (${root} == NULL) {
        cout << ${key} << " Code not found" << endl;
        return NULL;
    }
    if (${key} < KEY_OF(${root}->data)) ${root}->left = ${fn}(${root}->left, ${key});
    else if (${key} > KEY_OF(${root}->data)) ${root}->right = ${fn}(${root}->right, ${key});
    else {
        if (${root}->left == NULL && ${root}->right == NULL) {
            cout << ${key} << " no sub-branch" << endl;
            removedNone++;
            delete ${root};
            return NULL;
        }
        if (${root}->left == NULL || ${root}->right == NULL) {
            cout << ${key} << " one sub-branch" << endl;
            removedOne++;
            ${T}* child = (${root}->left != NULL) ? ${root}->left : ${root}->right;
            delete ${root};
            return child;
        }
        ${T}* succ = findMin(${root}->right);
        cout << ${key} << " two sub-branches, replaced by " << SHOW_OF(succ->data) << endl;
        removedTwo++;
        ${root}->data = succ->data;
        ${root}->right = deleteNode(${root}->right, KEY_OF(succ->data));
    }
    return ${root};
}""", params=("root", "key"), deps=("bst.struct", "bst.findMin", "bst.deleteNode"),
    aliases=("removecode", "removereport", "cleanup", "deletewithreport", "removeexpired"),
    desc="delete + prints which case, counts kinds (Lab 08 T3)")

add("bst.findNode", """
${T}* ${fn}(${T}* ${root}, int ${key}) {
    if (${root} == NULL || ${root}->data == ${key}) return ${root};
    ${T}* found = ${fn}(${root}->left, ${key});
    if (found != NULL) return found;
    return ${fn}(${root}->right, ${key});
}""", params=("root", "key"), deps=("bst.struct",),
    aliases=("findany", "searchbinarytree", "locate"),
    desc="find in ANY binary tree (not only BST)")

add("bst.addChild", """
${T}* ${fn}(${T}* ${root}, int ${parent}, int ${child}, char ${side}) {
    if (${root} == NULL) ${root} = makeNode(${parent});
    ${T}* p = findNode(${root}, ${parent});
    if (p == NULL) {
        cout << "Parent " << ${parent} << " not found" << endl;
        return ${root};
    }
    if (${side} == 'L' || ${side} == 'l') p->left = makeNode(${child});
    else p->right = makeNode(${child});
    return ${root};
}""", params=("root", "parent", "child", "side"),
    deps=("bst.struct", "bst.makeNode", "bst.findNode"),
    aliases=("buildfromedges", "link", "attach", "buildchart", "addchildnode"),
    desc="build a tree from lines 'parent child L/R' (Lab 08 T4-T7)")

add("bst.printLevels", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${T}* q[1000];
    int front = 0, rear = 0, level = 0;
    q[rear++] = ${root};
    while (front < rear) {
        int count = rear - front;
        cout << "Level " << level << ":";
        for (int i = 0; i < count; i++) {
            ${T}* curr = q[front++];
            cout << " " << SHOW_OF(curr->data);
            if (curr->left != NULL) q[rear++] = curr->left;
            if (curr->right != NULL) q[rear++] = curr->right;
        }
        cout << endl;
        level++;
    }
}""", params=("root",), deps=("bst.struct",),
    aliases=("levelorder", "printlevelorder", "levels", "eachlevel"),
    desc="'Level 0: 1' ... one line per level")

add("bst.printLeaves", """
void ${fn}(${T}* ${root}) {
    if (${root} == NULL) return;
    ${T}* q[1000];
    int front = 0, rear = 0;
    q[rear++] = ${root};
    while (front < rear) {
        ${T}* curr = q[front++];
        if (curr->left == NULL && curr->right == NULL) cout << SHOW_OF(curr->data) << " ";
        if (curr->left != NULL) q[rear++] = curr->left;
        if (curr->right != NULL) q[rear++] = curr->right;
    }
    cout << endl;
}""", params=("root",), deps=("bst.struct",),
    aliases=("noonebelow", "leafnodes", "printleafnodes", "showleaves"),
    desc="leaves, level by level")

add("bst.pathFromRoot", """
bool ${fn}(${T}* ${root}, int ${key}, int ${path}[], int& ${len}) {
    if (${root} == NULL) return false;
    ${path}[${len}++] = ${root}->data;
    if (${root}->data == ${key}) return true;
    if (${fn}(${root}->left, ${key}, ${path}, ${len})) return true;
    if (${fn}(${root}->right, ${key}, ${path}, ${len})) return true;
    ${len}--;
    return false;
}""", params=("root", "key", "path", "len"), deps=("bst.struct",),
    aliases=("chain", "rootpath", "pathto", "ancestors", "findpath"),
    desc="root -> key path into an array (any binary tree)")

add("bst.sibling", """
int ${fn}(${T}* ${root}, int ${key}) {
    if (${root} == NULL) return -1;
    if (${root}->left != NULL && ${root}->left->data == ${key})
        return ${root}->right != NULL ? ${root}->right->data : -1;
    if (${root}->right != NULL && ${root}->right->data == ${key})
        return ${root}->left != NULL ? ${root}->left->data : -1;
    int s = ${fn}(${root}->left, ${key});
    if (s != -1) return s;
    return ${fn}(${root}->right, ${key});
}""", params=("root", "key"), deps=("bst.struct",),
    aliases=("colleague", "getsibling", "brother"), desc="other child of the same parent (-1 = None)")

add("bst.bestRoute", """
int bestTotal = -1000000000;
int bestPath[1000];
int bestLen = 0;

void ${fn}(${T}* ${root}, int ${coins}[], int path[], int len, int sum) {
    if (${root} == NULL) return;
    path[len] = ${root}->data;
    len++;
    sum += ${coins}[${root}->data];
    if (${root}->left == NULL && ${root}->right == NULL) {
        if (sum > bestTotal) {
            bestTotal = sum;
            bestLen = len;
            for (int i = 0; i < len; i++) bestPath[i] = path[i];
        }
        return;
    }
    ${fn}(${root}->left, ${coins}, path, len, sum);
    ${fn}(${root}->right, ${coins}, path, len, sum);
}""", params=("root", "coins"), deps=("bst.struct",),
    aliases=("maxpath", "maxpathsum", "treasure", "bestpath", "maxroute"),
    desc="root-to-leaf route with most value, left wins ties (Lab 08 T5)")

add("bst.validate", """
bool ${fn}(${T}* ${root}, bool hasLow, int low, bool hasHigh, int high) {
    if (${root} == NULL) return true;
    if (hasLow && ${root}->data <= low) {
        cout << "Invalid, first wrong ID " << ${root}->data << ", it disagrees with " << low << endl;
        return false;
    }
    if (hasHigh && ${root}->data >= high) {
        cout << "Invalid, first wrong ID " << ${root}->data << ", it disagrees with " << high << endl;
        return false;
    }
    if (!${fn}(${root}->left, hasLow, low, true, ${root}->data)) return false;
    return ${fn}(${root}->right, true, ${root}->data, hasHigh, high);
}""", params=("root",), deps=("bst.struct",),
    aliases=("isbst", "isvalidbst", "checkbst", "fakerecord", "validbst"),
    desc="call (root, false, 0, false, 0); prints first wrong ID + ancestor (Lab 08 T6)")

add("bst.isFull", """
bool ${fn}(${T}* ${root}) {
    if (${root} == NULL) return true;
    if ((${root}->left == NULL) != (${root}->right == NULL)) return false;
    return ${fn}(${root}->left) && ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",), aliases=("full", "isfulltree", "fullbinary"),
    desc="every node has 0 or 2 children")

add("bst.isComplete", """
bool ${fn}(${T}* ${root}) {
    if (${root} == NULL) return true;
    ${T}* q[1000];
    int front = 0, rear = 0;
    bool gap = false;
    q[rear++] = ${root};
    while (front < rear) {
        ${T}* curr = q[front++];
        if (curr == NULL) {
            gap = true;
            continue;
        }
        if (gap) return false;
        q[rear++] = curr->left;
        q[rear++] = curr->right;
    }
    return true;
}""", params=("root",), deps=("bst.struct",),
    aliases=("neat", "iscompletetree", "complete", "completebinary"),
    desc="levels full, last one filled from the left")

add("bst.printOneChild", """
int ${fn}(${T}* ${root}) {
    if (${root} == NULL) return 0;
    int c = 0;
    if ((${root}->left == NULL) != (${root}->right == NULL)) {
        cout << ${root}->data << " ";
        c = 1;
    }
    return c + ${fn}(${root}->left) + ${fn}(${root}->right);
}""", params=("root",), deps=("bst.struct",),
    aliases=("freepass", "onechild", "singlechild", "halfnodes"),
    desc="prints nodes with exactly one child, returns how many")

add("bst.compareBranches", """
void ${fn}(${T}* ${a}, ${T}* ${b}) {
    int x[1000], y[1000], nx = 0, ny = 0;
    inorderToArray(${a}, x, nx);
    inorderToArray(${b}, y, ny);
    int both[1000], onlyA[1000], onlyB[1000];
    int nBoth = 0, nA = 0, nB = 0, i = 0, j = 0;
    while (i < nx && j < ny) {
        if (x[i] == y[j]) { both[nBoth++] = x[i]; i++; j++; }
        else if (x[i] < y[j]) onlyA[nA++] = x[i++];
        else onlyB[nB++] = y[j++];
    }
    while (i < nx) onlyA[nA++] = x[i++];
    while (j < ny) onlyB[nB++] = y[j++];
    cout << "Both:";
    for (int k = 0; k < nBoth; k++) cout << " " << both[k];
    cout << endl << "Only A:";
    for (int k = 0; k < nA; k++) cout << " " << onlyA[k];
    cout << endl << "Only B:";
    for (int k = 0; k < nB; k++) cout << " " << onlyB[k];
    cout << endl;
}""", params=("a", "b"), deps=("bst.struct", "bst.inorderToArray"),
    aliases=("common", "intersection", "twobranches", "mergecompare", "commonelements"),
    desc="both / only A / only B, sorted, no sorting needed (Lab 08 T8)")

add("bst.rangeQuery", """
int lookedAt = 0, inRange = 0;

void ${fn}(${T}* ${root}, int ${low}, int ${high}) {
    if (${root} == NULL) return;
    lookedAt++;
    if (${root}->data > ${low}) ${fn}(${root}->left, ${low}, ${high});
    if (${root}->data >= ${low} && ${root}->data <= ${high}) {
        cout << ${root}->data << " ";
        inRange++;
    }
    if (${root}->data < ${high}) ${fn}(${root}->right, ${low}, ${high});
}""", params=("root", "low", "high"), deps=("bst.struct",),
    aliases=("range", "inrange", "salesrange", "rangesearch", "printrange"),
    desc="values in [low, high], skips useless sides, counts nodes looked at (Lab 08 T9)")

add("bst.lca", """
${T}* ${fn}(${T}* ${root}, int ${a}, int ${b}) {
    while (${root} != NULL) {
        if (${a} < ${root}->data && ${b} < ${root}->data) ${root} = ${root}->left;
        else if (${a} > ${root}->data && ${b} > ${root}->data) ${root} = ${root}->right;
        else return ${root};
    }
    return NULL;
}""", params=("root", "a", "b"), deps=("bst.struct",),
    aliases=("lowestcommonancestor", "commonancestor", "boss", "commonboss"),
    desc="closest common ancestor in a BST")

add("bst.depthOf", """
int ${fn}(${T}* ${root}, int ${key}) {
    int d = 0;
    while (${root} != NULL) {
        if (${key} == ${root}->data) return d;
        ${root} = (${key} < ${root}->data) ? ${root}->left : ${root}->right;
        d++;
    }
    return -1;
}""", params=("root", "key"), deps=("bst.struct",), aliases=("level", "levelof", "nodedepth"),
    desc="edges from root to key (-1 = not found)")

add("bst.closestBoss", """
void ${fn}(${T}* ${root}, int ${a}, int ${b}) {
    int da = depthOf(${root}, ${a});
    int db = depthOf(${root}, ${b});
    cout << "(" << ${a} << ", " << ${b} << "): ";
    if (da == -1 || db == -1) {
        cout << "Employee not found" << endl;
        return;
    }
    ${T}* boss = lca(${root}, ${a}, ${b});
    int dl = depthOf(${root}, boss->data);
    cout << "boss " << boss->data << ", distance " << da + db - 2 * dl << endl;
}""", params=("root", "a", "b"), deps=("bst.struct", "bst.lca", "bst.depthOf"),
    aliases=("distance", "bossanddistance", "nodedistance"),
    desc="common boss + edge distance (Lab 08 T10)")

add("bst.checkRecords", """
void ${fn}(${T}* ${root}) {
    if (validate(${root}, false, 0, false, 0)) cout << "Valid" << endl;
}""", params=("root",), deps=("bst.struct", "bst.validate"),
    aliases=("validorinvalid", "checktree", "detectfake"),
    desc="prints Valid, or the first wrong ID and its ancestor")

# ---------------------------------------------------------------- AVL: LAB 09 Queue class
add("avl.queue", """
struct QueueNode {
    ${T}* treeNode;
    QueueNode* next;
};

class Queue {
private:
    QueueNode* front;
    QueueNode* rear;
    int count;
public:
    Queue() {
        front = NULL;
        rear = NULL;
        count = 0;
    }
    bool isEmpty() {
        return front == NULL;
    }
    int size() {
        return count;
    }
    void enqueue(${T}* n) {
        QueueNode* temp = new QueueNode;
        temp->treeNode = n;
        temp->next = NULL;
        if (rear == NULL) {
            front = temp;
            rear = temp;
        } else {
            rear->next = temp;
            rear = temp;
        }
        count++;
    }
    ${T}* dequeue() {
        if (isEmpty()) return NULL;
        QueueNode* temp = front;
        ${T}* n = temp->treeNode;
        front = front->next;
        if (front == NULL) rear = NULL;
        delete temp;
        count--;
        return n;
    }
};""", deps=("avl.struct",), aliases=("queueclass", "linkedlistqueue", "queuelinkedlist"),
    desc="Queue class (linked list) holding tree nodes (Lab 09 Q4)")

# ---------------------------------------------------------------- SORTING: LAB 07
add("sorting.item", """
const int SORT_MAX = 1000;
int swaps = 0;
int skippedGroups = 0;

void swapItems(${E} arr[], int i, int j) {
    if (i == j) return;
    ${E} t = arr[i];
    arr[i] = arr[j];
    arr[j] = t;
    swaps++;
}

void printArray(${E} arr[], int lo, int hi) {
    cout << "[";
    for (int i = lo; i <= hi; i++) {
        cout << SHOW_OF(arr[i]);
        if (i < hi) cout << ", ";
    }
    cout << "]";
}""", desc="swap + print helpers and the swaps / skippedGroups counters")

add("sorting.mergeParts", """
void ${fn}(${E} ${arr}[], int ${lo}, int ${mid}, int ${hi}) {
    static ${E} temp[SORT_MAX];
    int i = ${lo}, j = ${mid} + 1, k = 0;
    while (i <= ${mid} && j <= ${hi}) {
        if (COMPARE(${arr}[j], ${arr}[i])) temp[k++] = ${arr}[j++];   // right only if strictly first
        else temp[k++] = ${arr}[i++];                                 // ties keep the left one (stable)
    }
    while (i <= ${mid}) temp[k++] = ${arr}[i++];
    while (j <= ${hi}) temp[k++] = ${arr}[j++];
    for (int t = 0; t < k; t++) ${arr}[${lo} + t] = temp[t];
    cout << "Join: ";
    printArray(${arr}, ${lo}, ${hi});
    cout << endl;
}""", params=("arr", "lo", "mid", "hi"), deps=("sorting.item",),
    aliases=("merge", "join", "mergehalves"), desc="join two sorted halves (stable)")

add("sorting.mergeSort", """
void ${fn}(${E} ${arr}[], int ${lo}, int ${hi}) {
    if (${lo} >= ${hi}) return;
    int mid = (${lo} + ${hi}) / 2;
    cout << "Cut: ";
    printArray(${arr}, ${lo}, mid);
    cout << " | ";
    printArray(${arr}, mid + 1, ${hi});
    cout << endl;
    ${fn}(${arr}, ${lo}, mid);
    ${fn}(${arr}, mid + 1, ${hi});
    mergeParts(${arr}, ${lo}, mid, ${hi});
}""", params=("arr", "lo", "hi"), deps=("sorting.item", "sorting.mergeParts"),
    aliases=("mergesorttrace", "emergencylist", "ranking", "cutandjoin", "msort"),
    desc="call (arr, 0, n-1); prints every cut and join, counts comparisons (Lab 07 T1, T4)")

add("sorting.partitionLast", """
int ${fn}(${E} ${arr}[], int ${lo}, int ${hi}) {
    ${E} pivot = ${arr}[${hi}];
    int i = ${lo} - 1;
    for (int j = ${lo}; j < ${hi}; j++) {
        if (!COMPARE(pivot, ${arr}[j])) {             // not after the pivot (equal goes left)
            i++;
            swapItems(${arr}, i, j);
        }
    }
    swapItems(${arr}, i + 1, ${hi});
    return i + 1;
}""", params=("arr", "lo", "hi"), deps=("sorting.item",),
    aliases=("partition", "lomuto", "partitionlastpivot"),
    desc="last element = pivot, equal goes left")

add("sorting.quickSelect", """
${E} ${fn}(${E} ${arr}[], int ${n}, int ${lo}, int ${hi}, int ${target}) {
    if (${lo} > ${hi}) return ${E}();
    int p = partitionLast(${arr}, ${lo}, ${hi});
    cout << "Placed " << SHOW_OF(${arr}[p]) << " at position " << p << ": ";
    printArray(${arr}, 0, ${n} - 1);
    cout << endl;
    if (p == ${target}) return ${arr}[p];
    if (${target} < p) {
        if (p + 1 <= ${hi}) skippedGroups++;          // right group can't hold the answer
        return ${fn}(${arr}, ${n}, ${lo}, p - 1, ${target});
    }
    if (${lo} <= p - 1) skippedGroups++;              // left group can't hold the answer
    return ${fn}(${arr}, ${n}, p + 1, ${hi}, ${target});
}""", params=("arr", "n", "lo", "hi", "target"),
    deps=("sorting.item", "sorting.partitionLast"),
    aliases=("kthsmallest", "kth", "quickselectkth", "parcelcheck", "kthlightest"),
    desc="K-th in order: call (arr, n, 0, n-1, K-1); skips groups (Lab 07 T2)")

add("sorting.partitionFirst", """
int ${fn}(${E} ${arr}[], int ${lo}, int ${hi}) {
    ${E} pivot = ${arr}[${lo}];
    int i = ${lo};
    for (int j = ${lo} + 1; j <= ${hi}; j++) {
        if (COMPARE(${arr}[j], pivot)) {              // strictly before the pivot goes left
            i++;                                      // (equal goes right)
            swapItems(${arr}, i, j);
        }
    }
    swapItems(${arr}, ${lo}, i);
    return i;
}""", params=("arr", "lo", "hi"), deps=("sorting.item",),
    aliases=("partitionfirstdesc", "partitiondesc", "partitionfirstpivot"),
    desc="first element = pivot, equal goes right")

add("sorting.topK", """
void ${fn}(${E} ${arr}[], int ${n}, int ${lo}, int ${hi}, int ${k}) {
    if (${lo} > ${hi}) return;
    if (${lo} >= ${k}) {                              // whole group is outside the top K
        skippedGroups++;
        return;
    }
    int p = partitionFirst(${arr}, ${lo}, ${hi});
    cout << "Placed " << SHOW_OF(${arr}[p]) << " at position " << p << ": ";
    printArray(${arr}, 0, ${n} - 1);
    cout << endl;
    ${fn}(${arr}, ${n}, ${lo}, p - 1, ${k});
    ${fn}(${arr}, ${n}, p + 1, ${hi}, ${k});
}""", params=("arr", "n", "lo", "hi", "k"),
    deps=("sorting.item", "sorting.partitionFirst"),
    aliases=("topkquicksort", "topstudents", "examresult", "partialsort", "topmarks"),
    desc="sorts only the first K: call (arr, n, 0, n-1, K) (Lab 07 T5)")

add("sorting.quickSort", """
void ${fn}(${E} ${arr}[], int ${n}, int ${lo}, int ${hi}) {
    if (${lo} >= ${hi}) return;
    int p = partitionLast(${arr}, ${lo}, ${hi});
    cout << "Placed " << SHOW_OF(${arr}[p]) << " at position " << p << ": ";
    printArray(${arr}, 0, ${n} - 1);
    cout << endl;
    ${fn}(${arr}, ${n}, ${lo}, p - 1);
    ${fn}(${arr}, ${n}, p + 1, ${hi});
}""", params=("arr", "n", "lo", "hi"), deps=("sorting.item", "sorting.partitionLast"),
    aliases=("qsort", "quicksortfull"), desc="full quick sort, call (arr, n, 0, n-1)")

add("sorting.radixSort", """
void ${fn}(${E} ${arr}[], int ${n}) {
    bool descending = ${RADIX_DESC};
    int maxVal = KEY_OF(${arr}[0]);
    for (int i = 1; i < ${n}; i++)
        if (KEY_OF(${arr}[i]) > maxVal) maxVal = KEY_OF(${arr}[i]);
    int rounds = 0;
    for (int m = maxVal; m > 0; m /= 10) rounds++;
    cout << "Largest: " << maxVal << ", rounds: " << rounds << endl;

    static ${E} box[10][SORT_MAX];
    int boxCount[10];
    int place = 1;
    for (int r = 1; r <= rounds; r++) {
        for (int b = 0; b < 10; b++) boxCount[b] = 0;
        for (int i = 0; i < ${n}; i++) {
            int d = (KEY_OF(${arr}[i]) / place) % 10;
            box[d][boxCount[d]++] = ${arr}[i];
        }
        cout << "Round " << r << " boxes:" << endl;
        for (int b = 0; b < 10; b++) {
            cout << "  " << b << ":";
            for (int i = 0; i < boxCount[b]; i++) cout << " " << SHOW_OF(box[b][i]);
            cout << endl;
        }
        int k = 0;
        for (int step = 0; step < 10; step++) {
            int b = descending ? 9 - step : step;     // largest first: box 9 first
            for (int i = 0; i < boxCount[b]; i++) ${arr}[k++] = box[b][i];
        }
        cout << "List after round " << r << ": ";
        printArray(${arr}, 0, ${n} - 1);
        cout << endl;
        place *= 10;
    }
}""", params=("arr", "n"), deps=("sorting.item",),
    aliases=("radix", "bucketsort", "trackingcodes", "concerttickets", "digitsort", "lsd"),
    desc="10 boxes per digit (key must be a whole number >= 0) (Lab 07 T3, T5b)")

add("sorting.printDuplicates", """
void ${fn}(${E} ${arr}[], int ${n}) {
    bool any = false;
    for (int i = 1; i < ${n}; i++) {
        if (KEY_OF(${arr}[i]) == KEY_OF(${arr}[i - 1]) && (i == 1 || KEY_OF(${arr}[i]) != KEY_OF(${arr}[i - 2]))) {
            cout << KEY_OF(${arr}[i]) << " ";
            any = true;
        }
    }
    if (!any) cout << "None";
    cout << endl;
}""", params=("arr", "n"), aliases=("duplicates", "repeated", "fakes", "showduplicates"),
    desc="keys appearing more than once (array must be sorted)")

# ---------------------------------------------------------------- BACKTRACKING: LAB 06
add("backtracking.lockCode", """
void fillPosition(int pos, int N, int currentSum, int targetSum, string currentCode,
                  bool used[], string targetCode, bool& found);

void tryDigits(int digit, int pos, int N, int currentSum, int targetSum, string currentCode,
               bool used[], string targetCode, bool& found) {
    if (digit > 9) return;
    bool leadingZero = (pos == 0 && digit == 0);
    if (!leadingZero && !used[digit] && currentSum + digit <= targetSum) {
        used[digit] = true;
        fillPosition(pos + 1, N, currentSum + digit, targetSum,
                     currentCode + char('0' + digit), used, targetCode, found);
        used[digit] = false;
    }
    tryDigits(digit + 1, pos, N, currentSum, targetSum, currentCode, used, targetCode, found);
}

void fillPosition(int pos, int N, int currentSum, int targetSum, string currentCode,
                  bool used[], string targetCode, bool& found) {
    if (pos == N) {
        if (currentSum == targetSum) {
            cout << currentCode << endl;
            if (currentCode == targetCode) found = true;
        }
        return;
    }
    tryDigits(0, pos, N, currentSum, targetSum, currentCode, used, targetCode, found);
}

void ${fn}(int ${n}, int ${sum}, string ${target}) {
    bool used[10] = {false};
    bool found = false;
    if (${n} >= 1 && ${n} <= 10) fillPosition(0, ${n}, 0, ${sum}, "", used, ${target}, found);
    cout << "Target " << ${target} << (found ? " found" : " not found") << endl;
}""", params=("n", "sum", "target"),
    aliases=("lockcodes", "digitallock", "lock", "generatecodes"),
    desc="N digits, no repeats, digit sum, no leading 0, recursion only (Lab 06 Q1)")

add("backtracking.relayRunners", """
const int MAX_RUNNERS = 10;
int R = 0;
int stamina[MAX_RUNNERS];
int speed[MAX_RUNNERS];
int order[MAX_RUNNERS];
bool usedRunner[MAX_RUNNERS];
int validOrders = 0;

bool canFollow(int a, int b) {
    return speed[a] - speed[b] >= stamina[b] - stamina[a];
}

double averageStamina() {
    double total = 0;
    for (int i = 0; i < R; i++) total += stamina[i];
    return total / R;
}

void ${fn}(int ${pos}) {
    if (${pos} == R) {
        validOrders++;
        for (int i = 0; i < R; i++) cout << "R" << order[i] + 1 << " ";
        cout << endl;
        return;
    }
    double avg = averageStamina();
    for (int r = 0; r < R; r++) {
        if (usedRunner[r]) continue;
        if (${pos} >= R - 2 && stamina[r] < avg) continue;
        if (${pos} > 0) {
            int prev = order[${pos} - 1];
            if (!canFollow(prev, r)) continue;
            bool swapStillValid = canFollow(r, prev) && (${pos} < 2 || canFollow(order[${pos} - 2], r));
            if (swapStillValid) continue;
        }
        usedRunner[r] = true;
        order[${pos}] = r;
        ${fn}(${pos} + 1);
        usedRunner[r] = false;
    }
}""", params=("pos",), aliases=("relay", "runners", "runningorder", "placerunners"),
    desc="Lab 06 Q2. a can hand to b if speed[a] - speed[b] >= stamina[b] - stamina[a] "
         "(same as speed+stamina of a >= that of b). Set R, stamina[], speed[] in main, call with 0")

add("backtracking.rescue", """
const int ROWS = 4, COLS = 4;
int people[ROWS][COLS] = {
    {8, 12, -1, 6},
    {5, 10, 7, -1},
    {-1, 9, 15, 4},
    {6, -1, 8, 11}
};
int unitsNeeded[ROWS][COLS] = {
    {2, 3, -1, 2},
    {1, 3, 2, -1},
    {-1, 2, 4, 1},
    {2, -1, 2, 3}
};
int CAPACITY = 12;
const int HIGH_RISK = 10;
bool chosen[ROWS][COLS];
bool bestChosen[ROWS][COLS];
int bestPeople = -1, bestUnits = 0;

int extraUnits(int highRisk) {
    return highRisk >= 2 ? 1 : 0;
}

bool rowNeedsRescue(int r) {
    for (int c = 0; c < COLS; c++)
        if (people[r][c] > 0) return true;
    return false;
}

void ${fn}(int ${cell}, int usedUnits, int saved, int highRisk, bool rowHasPick) {
    int r = ${cell} / COLS, c = ${cell} % COLS;
    if (${cell} > 0 && c == 0) {
        if (rowNeedsRescue(r - 1) && !rowHasPick) return;
        rowHasPick = false;
    }
    if (${cell} == ROWS * COLS) {
        int total = usedUnits + extraUnits(highRisk);
        if (total <= CAPACITY && saved > bestPeople) {
            bestPeople = saved;
            bestUnits = total;
            for (int i = 0; i < ROWS; i++)
                for (int j = 0; j < COLS; j++) bestChosen[i][j] = chosen[i][j];
        }
        return;
    }
    if (people[r][c] > 0 && unitsNeeded[r][c] > 0) {
        int newHigh = highRisk + (people[r][c] >= HIGH_RISK ? 1 : 0);
        int newUnits = usedUnits + unitsNeeded[r][c];
        if (newUnits + extraUnits(newHigh) <= CAPACITY) {
            chosen[r][c] = true;
            ${fn}(${cell} + 1, newUnits, saved + people[r][c], newHigh, true);
            chosen[r][c] = false;
        }
    }
    ${fn}(${cell} + 1, usedUnits, saved, highRisk, rowHasPick);
}

void printRescue() {
    if (bestPeople == -1) {
        cout << "No valid allocation exists" << endl;
        return;
    }
    cout << "Selected:";
    for (int i = 0; i < ROWS; i++)
        for (int j = 0; j < COLS; j++)
            if (bestChosen[i][j]) cout << " (" << i << "," << j << ")";
    cout << endl << "People rescued: " << bestPeople << endl;
    cout << "Units used: " << bestUnits << endl;
    cout << "Units remaining: " << CAPACITY - bestUnits << endl;
}""", params=("cell",), aliases=("rescuemission", "disaster", "selectskip", "rescueareas"),
    desc="Lab 06 Q4 select/skip. Assumes HIGH_RISK = 10+ people and +1 unit once 2 are picked. "
         "Call (0, 0, 0, 0, false) then printRescue()")

# ---------------------------------------------------------------- LAB 11: COMPLETE PROGRAMS
add("lab11.campusNavigation", r"""
// Task 1: Smart Campus Navigation  (Graph representation + BFS + DFS)
// Only <iostream>: arrays, structs and linked lists.
#include <iostream>
using namespace std;

const int MAX = 20;

int N;                      // number of buildings
string names[MAX];          // building names (index 0 = Main Gate)
int adj[MAX][MAX];          // adjacency matrix: 1 = walkway, 0 = none

// ---------- Adjacency list (linked list), built from the matrix ----------
struct ListNode {
    int v;
    ListNode* next;
};
ListNode* head[MAX];

void clearList() {
    for (int i = 0; i < N; i++) {
        while (head[i] != NULL) {
            ListNode* temp = head[i];
            head[i] = head[i]->next;
            delete temp;
        }
    }
}

// Rebuild the whole list from the matrix (call after every change)
void buildList() {
    clearList();
    for (int u = 0; u < N; u++) {
        ListNode* tail = NULL;
        for (int v = 0; v < N; v++) {
            if (adj[u][v] == 1) {
                ListNode* node = new ListNode;
                node->v = v;
                node->next = NULL;
                if (head[u] == NULL) head[u] = node;     // first neighbour
                else tail->next = node;                  // add at end (keeps order)
                tail = node;
            }
        }
    }
}

// ---------- Queue (linked list) for BFS ----------
struct QNode {
    int data;
    QNode* next;
};

class Queue {
private:
    QNode* front;
    QNode* rear;
public:
    Queue() { front = NULL; rear = NULL; }
    ~Queue() { while (!isEmpty()) dequeue(); }
    bool isEmpty() { return front == NULL; }

    void enqueue(int x) {
        QNode* temp = new QNode;
        temp->data = x;
        temp->next = NULL;
        if (rear == NULL) { front = temp; rear = temp; }
        else { rear->next = temp; rear = temp; }
    }

    int dequeue() {
        QNode* temp = front;
        int x = temp->data;
        front = front->next;
        if (front == NULL) rear = NULL;
        delete temp;
        return x;
    }
};

// ---------- Input helpers ----------
int readInt(string prompt) {
    int x;
    cout << prompt;
    if (!(cin >> x)) {                       // not a number
        cin.clear();
        x = -1;
    }
    cin.ignore(1000, '\n');                  // throw away the rest of the line
    return x;
}

int readBuilding(string prompt) {
    int b = readInt(prompt);
    if (b < 0 || b >= N) {
        cout << "  Invalid building number (0 to " << N - 1 << ")." << endl;
        return -1;
    }
    return b;
}

void listBuildings() {
    for (int i = 0; i < N; i++) cout << "  " << i << ". " << names[i] << endl;
}

// ---------- BFS: fills dist[] (walkways from src) and parent[] ----------
void bfs(int src, int dist[], int parent[]) {
    for (int i = 0; i < N; i++) {
        dist[i] = -1;                        // -1 = not reached
        parent[i] = -1;
    }
    Queue q;
    dist[src] = 0;
    q.enqueue(src);

    while (!q.isEmpty()) {
        int u = q.dequeue();
        for (ListNode* curr = head[u]; curr != NULL; curr = curr->next) {
            int v = curr->v;
            if (dist[v] == -1) {             // not visited yet
                dist[v] = dist[u] + 1;
                parent[v] = u;               // remember how we got here
                q.enqueue(v);
            }
        }
    }
}

// Print route by following parent[] back to the start (recursion prints in order)
void printRoute(int parent[], int v) {
    if (parent[v] == -1) {
        cout << names[v];
        return;
    }
    printRoute(parent, parent[v]);
    cout << " -> " << names[v];
}

// ---------- DFS: marks everything reachable from u ----------
void dfs(int u, bool visited[]) {
    visited[u] = true;
    for (ListNode* curr = head[u]; curr != NULL; curr = curr->next) {
        if (!visited[curr->v]) dfs(curr->v, visited);
    }
}

// After closing a walkway: warn about buildings the gate can't reach
void checkReachability() {
    bool visited[MAX] = {false};
    dfs(0, visited);
    bool allOk = true;
    for (int i = 0; i < N; i++) {
        if (!visited[i]) {
            cout << "  WARNING: " << names[i] << " is unreachable from " << names[0] << "!" << endl;
            allOk = false;
        }
    }
    if (allOk) cout << "  All buildings are still reachable from " << names[0] << "." << endl;
}

// ---------- Menu actions ----------
void addWalkway() {
    listBuildings();
    int a = readBuilding("First building: ");
    if (a == -1) return;
    int b = readBuilding("Second building: ");
    if (b == -1) return;
    if (a == b) { cout << "  A walkway needs two different buildings." << endl; return; }
    if (adj[a][b] == 1) { cout << "  That walkway already exists." << endl; return; }
    adj[a][b] = 1;
    adj[b][a] = 1;                           // two-way walkway
    buildList();
    cout << "  Walkway added: " << names[a] << " <-> " << names[b] << endl;
}

void closeWalkway() {
    listBuildings();
    int a = readBuilding("First building: ");
    if (a == -1) return;
    int b = readBuilding("Second building: ");
    if (b == -1) return;
    if (adj[a][b] == 0) { cout << "  There is no walkway between them." << endl; return; }
    adj[a][b] = 0;
    adj[b][a] = 0;
    buildList();
    cout << "  Walkway closed: " << names[a] << " <-> " << names[b] << endl;
    checkReachability();                     // DFS check
}

void showMap() {
    cout << "\nAdjacency matrix:" << endl << "     ";
    for (int j = 0; j < N; j++) cout << j << " ";
    cout << endl;
    for (int i = 0; i < N; i++) {
        cout << "  " << i << ": ";
        for (int j = 0; j < N; j++) cout << adj[i][j] << " ";
        cout << endl;
    }
    cout << "\nAdjacency list:" << endl;
    for (int u = 0; u < N; u++) {
        cout << "  " << names[u] << ": ";
        for (ListNode* curr = head[u]; curr != NULL; curr = curr->next)
            cout << names[curr->v] << " -> ";
        cout << "NULL" << endl;
    }
}

void findRoute() {
    listBuildings();
    int a = readBuilding("From: ");
    if (a == -1) return;
    int b = readBuilding("To: ");
    if (b == -1) return;

    int dist[MAX], parent[MAX];
    bfs(a, dist, parent);
    if (dist[b] == -1) {
        cout << "  No route from " << names[a] << " to " << names[b] << "." << endl;
        return;
    }
    cout << "  Route: ";
    printRoute(parent, b);
    cout << "  (" << dist[b] << " walkways)" << endl;
}

void showLevels() {
    int dist[MAX], parent[MAX];
    bfs(0, dist, parent);
    for (int level = 1; level <= 3; level++) {
        cout << "  " << level << " walkway(s) from " << names[0] << ": ";
        bool any = false;
        for (int i = 0; i < N; i++) {
            if (dist[i] == level) {
                if (any) cout << ", ";
                cout << names[i];
                any = true;
            }
        }
        if (!any) cout << "(none)";
        cout << endl;
    }
}

int main() {
    N = readInt("Number of buildings (2 to 20): ");
    if (N < 2 || N > MAX) { cout << "Invalid number of buildings." << endl; return 0; }

    cout << "Enter building names (building 0 is the main gate):" << endl;
    for (int i = 0; i < N; i++) {
        cout << "  Building " << i << ": ";
        getline(cin, names[i]);
    }

    for (int i = 0; i < N; i++) {
        head[i] = NULL;
        for (int j = 0; j < N; j++) adj[i][j] = 0;
    }

    int M = readInt("Number of walkways: ");
    cout << "Enter each walkway as two building numbers (e.g. 0 1):" << endl;
    for (int k = 0; k < M; k++) {
        int a, b;
        cin >> a >> b;
        if (a >= 0 && a < N && b >= 0 && b < N && a != b) {
            adj[a][b] = 1;
            adj[b][a] = 1;
        } else {
            cout << "  Skipped invalid walkway " << a << " " << b << endl;
        }
    }
    cin.ignore(1000, '\n');
    buildList();

    while (true) {
        cout << "\n----- CAMPUS MENU -----" << endl
             << " 1. Add a walkway" << endl
             << " 2. Close a walkway" << endl
             << " 3. Show the map" << endl
             << " 4. Find a route" << endl
             << " 5. Buildings 1, 2, 3 walkways from the gate" << endl
             << " 0. Exit" << endl;
        int choice = readInt("Choice: ");

        if (choice == 1) addWalkway();
        else if (choice == 2) closeWalkway();
        else if (choice == 3) showMap();
        else if (choice == 4) findRoute();
        else if (choice == 5) showLevels();
        else if (choice == 0) break;
        else cout << "  Invalid choice." << endl;

        if (!cin) break;                     // input ended
    }

    clearList();
    cout << "Goodbye!" << endl;
    return 0;
}
""", aliases=('campus', 'smartcampus', 'navigation', 'lab11task1'),
    desc='Lab 11 T1: BFS route, BFS levels, DFS reachability, menu', whole=True)

add("lab11.pipelineInspector", r"""
// Task 2: Water Pipeline Inspector  (DFS + Cycle Detection)
// Only <iostream>: arrays and recursion.
#include <iostream>
using namespace std;

const int MAX = 20;

int oldNet[MAX][MAX];        // undirected: oldNet[a][b] = oldNet[b][a] = 1
int newNet[MAX][MAX];        // directed:   newNet[a][b] = 1 means a -> b

int parentArr[MAX];          // DFS tree: who discovered each junction
bool visited[MAX];           // used by the undirected check
int state[MAX];              // used by the directed check: 0, 1, 2
int loopStart, loopEnd;      // the pipe loopEnd -> loopStart closes the loop

// ---------------------------------------------------------------
//  UNDIRECTED: DFS with parent[]
//  A visited neighbour that is NOT my parent = a loop
// ---------------------------------------------------------------
bool dfsUndirected(int u, int n) {
    visited[u] = true;
    for (int v = 0; v < n; v++) {
        if (oldNet[u][v] == 1) {
            if (!visited[v]) {
                parentArr[v] = u;
                if (dfsUndirected(v, n)) return true;    // loop found deeper: stop
            } else if (v != parentArr[u]) {
                loopStart = v;                           // v is an ancestor of u
                loopEnd = u;
                return true;
            }
        }
    }
    return false;
}

// ---------------------------------------------------------------
//  DIRECTED: DFS with 3 states
//  0 = not visited, 1 = in current path, 2 = finished
//  Reaching a junction with state 1 = a loop
// ---------------------------------------------------------------
bool dfsDirected(int u, int n) {
    state[u] = 1;                                        // on the current path
    for (int v = 0; v < n; v++) {
        if (newNet[u][v] == 1) {
            if (state[v] == 1) {                         // back to the path: loop
                loopStart = v;
                loopEnd = u;
                return true;
            }
            if (state[v] == 0) {
                parentArr[v] = u;
                if (dfsDirected(v, n)) return true;
            }
            // state 2: already finished, no loop through it
        }
    }
    state[u] = 2;                                        // leaving the path
    return false;
}

// Run DFS from every junction (the network may be in pieces)
bool findLoop(int n, bool directed) {
    for (int i = 0; i < n; i++) {
        visited[i] = false;
        state[i] = 0;
        parentArr[i] = -1;
    }
    for (int s = 0; s < n; s++) {
        if (directed) {
            if (state[s] == 0 && dfsDirected(s, n)) return true;
        } else {
            if (!visited[s] && dfsUndirected(s, n)) return true;
        }
    }
    return false;
}

// Loop = loopStart -> ... -> loopEnd -> loopStart
// Walk parent[] from loopEnd back to loopStart, then print it reversed
void printLoop() {
    int path[MAX];
    int len = 0;
    int curr = loopEnd;
    while (curr != loopStart) {
        path[len++] = curr;
        curr = parentArr[curr];
    }
    path[len++] = loopStart;

    cout << "  Loop found: ";
    for (int i = len - 1; i >= 0; i--) cout << path[i] << " -> ";
    cout << loopStart << endl;
}

// Find a loop, remove one pipe, repeat until no loop is left
int inspect(int n, bool directed) {
    int removedA[MAX * MAX], removedB[MAX * MAX];
    int removed = 0;

    while (findLoop(n, directed)) {
        printLoop();
        // Suggest the pipe that closes the loop: loopEnd -> loopStart
        if (directed) {
            cout << "  Remove pipe " << loopEnd << " -> " << loopStart << endl;
            newNet[loopEnd][loopStart] = 0;
        } else {
            cout << "  Remove pipe " << loopEnd << " - " << loopStart << endl;
            oldNet[loopEnd][loopStart] = 0;
            oldNet[loopStart][loopEnd] = 0;
        }
        removedA[removed] = loopEnd;
        removedB[removed] = loopStart;
        removed++;
    }

    if (removed == 0) {
        cout << "  No loops found." << endl;
    } else {
        cout << "  Pipes removed: ";
        for (int i = 0; i < removed; i++) {
            cout << removedA[i] << (directed ? "->" : "-") << removedB[i];
            if (i < removed - 1) cout << ", ";
        }
        cout << endl;
    }
    cout << "  Network is safe. Pipes removed: " << removed << endl;
    return removed;
}

// Read N, M and M pipes into a matrix
int readNetwork(int g[MAX][MAX], bool directed) {
    int n, m;
    cout << "Number of junctions (1 to " << MAX << "): ";
    cin >> n;
    if (n < 1 || n > MAX) {
        cout << "Invalid number of junctions." << endl;
        return -1;
    }
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) g[i][j] = 0;

    cout << "Number of pipes: ";
    cin >> m;
    cout << "Enter each pipe as two junction numbers"
         << (directed ? " (a b means water flows a -> b):" : ":") << endl;
    for (int k = 0; k < m; k++) {
        int a, b;
        cin >> a >> b;
        if (a < 0 || a >= n || b < 0 || b >= n || a == b) {
            cout << "  Skipped invalid pipe " << a << " " << b << endl;
            continue;
        }
        g[a][b] = 1;
        if (!directed) g[b][a] = 1;
    }
    return n;
}

int main() {
    cout << "=== OLD NETWORK (two-way pipes) ===" << endl;
    int n1 = readNetwork(oldNet, false);
    if (n1 == -1) return 0;

    cout << "\n=== NEW NETWORK (one-way pipes) ===" << endl;
    int n2 = readNetwork(newNet, true);
    if (n2 == -1) return 0;

    cout << "\n--- Inspecting old network ---" << endl;
    int r1 = inspect(n1, false);

    cout << "\n--- Inspecting new network ---" << endl;
    int r2 = inspect(n2, true);

    cout << "\nBoth networks are safe. Total pipes removed: " << r1 + r2 << endl;
    return 0;
}
""", aliases=('pipeline', 'waterpipeline', 'pipes', 'lab11task2'),
    desc='Lab 11 T2: undirected + directed cycle finding and removal', whole=True)

add("lab11.factoryLine", r"""
// Task 3: Factory Production Line  (Topological Sort - Kahn's algorithm)
// Only <iostream>: arrays, structs and a linked-list queue.
#include <iostream>
using namespace std;

const int MAX = 20;

int N;
string names[MAX];
int hours[MAX];
int dep[MAX][MAX];           // dep[a][b] = 1 means a must finish before b
int indegree[MAX];           // how many steps must finish before this one
int order[MAX];              // topological order found by Kahn

int ES[MAX];                 // earliest start
int EF[MAX];                 // earliest finish = ES + hours
int decidedBy[MAX];          // which step set this step's start time (-1 = none)

// ---------- Queue (linked list) ----------
struct QNode {
    int data;
    QNode* next;
};

class Queue {
private:
    QNode* front;
    QNode* rear;
public:
    Queue() { front = NULL; rear = NULL; }
    ~Queue() { while (!isEmpty()) dequeue(); }
    bool isEmpty() { return front == NULL; }

    void enqueue(int x) {
        QNode* temp = new QNode;
        temp->data = x;
        temp->next = NULL;
        if (rear == NULL) { front = temp; rear = temp; }
        else { rear->next = temp; rear = temp; }
    }

    int dequeue() {
        QNode* temp = front;
        int x = temp->data;
        front = front->next;
        if (front == NULL) rear = NULL;
        delete temp;
        return x;
    }
};

// ---------- Table printing without <iomanip> ----------
int digits(int x) {
    int d = 1;
    while (x >= 10) { x /= 10; d++; }
    return d;
}

void printText(string s, int width) {
    cout << s;
    for (int i = (int)s.length(); i < width; i++) cout << ' ';
}

void printNum(int x, int width) {
    cout << x;
    for (int i = digits(x); i < width; i++) cout << ' ';
}

// ---------- Kahn's algorithm ----------
// Returns how many steps were placed. Less than N = there is a cycle.
int kahn() {
    for (int v = 0; v < N; v++) {
        indegree[v] = 0;
        for (int u = 0; u < N; u++)
            if (dep[u][v] == 1) indegree[v]++;
    }

    Queue q;
    for (int v = 0; v < N; v++)
        if (indegree[v] == 0) q.enqueue(v);          // no prerequisites: can start

    int count = 0;
    while (!q.isEmpty()) {
        int u = q.dequeue();
        order[count++] = u;
        for (int v = 0; v < N; v++) {
            if (dep[u][v] == 1) {
                indegree[v]--;                        // u is done: one less to wait for
                if (indegree[v] == 0) q.enqueue(v);   // all prerequisites done
            }
        }
    }
    return count;
}

// ---------- Earliest start / finish, in topological order ----------
void computeTimes() {
    for (int i = 0; i < N; i++) {
        ES[i] = 0;
        decidedBy[i] = -1;
    }
    for (int k = 0; k < N; k++) {
        int u = order[k];
        EF[u] = ES[u] + hours[u];
        for (int v = 0; v < N; v++) {
            if (dep[u][v] == 1 && EF[u] > ES[v]) {   // v must wait for the LATEST prerequisite
                ES[v] = EF[u];
                decidedBy[v] = u;
            }
        }
    }
}

// Walk back through decidedBy[], print in order (recursion)
void printCriticalPath(int v) {
    if (decidedBy[v] == -1) {
        cout << names[v];
        return;
    }
    printCriticalPath(decidedBy[v]);
    cout << " -> " << names[v];
}

int main() {
    cout << "Number of steps (1 to " << MAX << "): ";
    cin >> N;
    if (N < 1 || N > MAX) { cout << "Invalid number of steps." << endl; return 0; }
    cin.ignore(1000, '\n');

    for (int i = 0; i < N; i++) {
        cout << "Step " << i << " name: ";
        getline(cin, names[i]);
        cout << "Hours for " << names[i] << ": ";
        cin >> hours[i];
        cin.ignore(1000, '\n');
        if (hours[i] < 0) hours[i] = 0;
    }

    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) dep[i][j] = 0;

    int M;
    cout << "Number of dependencies: ";
    cin >> M;
    cout << "Enter each as 'a b' (step a must finish before step b):" << endl;
    for (int k = 0; k < M; k++) {
        int a, b;
        cin >> a >> b;
        if (a < 0 || a >= N || b < 0 || b >= N || a == b) {
            cout << "  Skipped invalid dependency " << a << " " << b << endl;
            continue;
        }
        dep[a][b] = 1;
    }

    // 1. Kahn's algorithm
    int placed = kahn();
    if (placed < N) {
        cout << "\nInvalid production plan (the dependencies contain a cycle)." << endl;
        return 0;
    }

    cout << "\nValid order: ";
    for (int k = 0; k < N; k++) {
        cout << names[order[k]];
        if (k < N - 1) cout << " -> ";
    }
    cout << endl;

    // 2. Earliest start / finish table
    computeTimes();
    cout << "\n";
    printText("Step", 16); printText("Hours", 8); printText("Start", 8); printText("Finish", 8);
    cout << endl;
    cout << "----------------------------------------" << endl;
    for (int k = 0; k < N; k++) {
        int u = order[k];
        printText(names[u], 16);
        printNum(hours[u], 8);
        printNum(ES[u], 8);
        printNum(EF[u], 8);
        cout << endl;
    }

    // 3. Minimum hours = the latest finish time
    int last = 0;
    for (int i = 1; i < N; i++)
        if (EF[i] > EF[last]) last = i;
    cout << "\nMinimum hours to build one car: " << EF[last] << endl;

    // 4. Critical path: walk back from the step that finishes last
    cout << "Critical path: ";
    printCriticalPath(last);
    cout << endl;

    return 0;
}
""", aliases=('factory', 'productionline', 'carfactory', 'lab11task3'),
    desc='Lab 11 T3: Kahn, earliest start/finish, critical path', whole=True)

add("lab11.foodDelivery", r"""
// Task 4: Food Delivery App  (Dijkstra's Algorithm)
// Only <iostream>: arrays and recursion.
#include <iostream>
using namespace std;

const int MAX = 20;
const int INF = 1000000000;      // "no route"

int N;
string names[MAX];
int roadTime[MAX][MAX];          // minutes, 0 = no road (two-way roads)

// ---------- Dijkstra: fills dist[] and parent[] from src ----------
void dijkstra(int src, int dist[], int parent[]) {
    bool done[MAX];
    for (int i = 0; i < N; i++) {
        dist[i] = INF;
        parent[i] = -1;
        done[i] = false;
    }
    dist[src] = 0;

    for (int count = 0; count < N; count++) {
        // 1. pick the closest area that is not done yet
        int u = -1;
        for (int i = 0; i < N; i++)
            if (!done[i] && (u == -1 || dist[i] < dist[u])) u = i;
        if (dist[u] == INF) break;                 // the rest can't be reached
        done[u] = true;

        // 2. relax: is going through u faster?
        for (int v = 0; v < N; v++) {
            if (roadTime[u][v] != 0 && !done[v] && dist[u] + roadTime[u][v] < dist[v]) {
                dist[v] = dist[u] + roadTime[u][v];
                parent[v] = u;
            }
        }
    }
}

// Print the route start -> ... -> v (recursion gives the right order)
void printPath(int parent[], int v) {
    if (parent[v] == -1) {
        cout << names[v];
        return;
    }
    printPath(parent, parent[v]);
    cout << " -> " << names[v];
}

// Same, but without the first area (used to join two routes)
void printPathTail(int parent[], int v) {
    if (parent[v] == -1) return;
    printPathTail(parent, parent[v]);
    cout << " -> " << names[v];
}

int readArea(string prompt) {
    int a;
    cout << prompt;
    cin >> a;
    if (!cin || a < 0 || a >= N) {
        cin.clear();
        cin.ignore(1000, '\n');
        return -1;
    }
    return a;
}

void listAreas() {
    for (int i = 0; i < N; i++) cout << "  " << i << ". " << names[i] << endl;
}

int main() {
    cout << "Number of areas (2 to " << MAX << "): ";
    cin >> N;
    if (N < 2 || N > MAX) { cout << "Invalid number of areas." << endl; return 0; }
    cin.ignore(1000, '\n');

    for (int i = 0; i < N; i++) {
        cout << "Area " << i << " name: ";
        getline(cin, names[i]);
    }
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) roadTime[i][j] = 0;

    int M;
    cout << "Number of roads: ";
    cin >> M;
    cout << "Enter each road as 'a b minutes':" << endl;
    for (int k = 0; k < M; k++) {
        int a, b, t;
        cin >> a >> b >> t;
        if (a < 0 || a >= N || b < 0 || b >= N || a == b || t <= 0) {
            cout << "  Skipped invalid road " << a << " " << b << " " << t << endl;
            continue;
        }
        roadTime[a][b] = t;
        roadTime[b][a] = t;                        // two-way road
    }

    // ---------- 1. Fastest route restaurant -> customer ----------
    cout << endl;
    listAreas();
    int restaurant = readArea("Restaurant area: ");
    int customer = readArea("Customer area: ");
    if (restaurant == -1 || customer == -1) { cout << "Invalid area." << endl; return 0; }

    int distR[MAX], parentR[MAX];
    dijkstra(restaurant, distR, parentR);

    if (distR[customer] == INF) {
        cout << "\nDelivery not possible to this area" << endl;
        return 0;
    }
    int normalTime = distR[customer];
    cout << "\nFastest route: ";
    printPath(parentR, customer);
    cout << "  (" << normalTime << " min)" << endl;

    // ---------- 2. Which of the 3 riders reaches the restaurant first ----------
    int rider[3];
    for (int r = 0; r < 3; r++) {
        cout << "Rider " << r + 1;
        rider[r] = readArea(" area: ");
        if (rider[r] == -1) { cout << "Invalid area." << endl; return 0; }
    }

    int bestRider = -1;
    int bestDist[MAX], bestParent[MAX];
    for (int r = 0; r < 3; r++) {
        int d[MAX], p[MAX];
        dijkstra(rider[r], d, p);                  // run from the rider's area
        cout << "  Rider " << r + 1 << " (" << names[rider[r]] << ") to restaurant: ";
        if (d[restaurant] == INF) cout << "cannot reach" << endl;
        else cout << d[restaurant] << " min" << endl;

        if (d[restaurant] != INF && (bestRider == -1 || d[restaurant] < bestDist[restaurant])) {
            bestRider = r;
            for (int i = 0; i < N; i++) { bestDist[i] = d[i]; bestParent[i] = p[i]; }
        }
    }

    if (bestRider == -1) {
        cout << "No rider can reach the restaurant." << endl;
    } else {
        int toRestaurant = bestDist[restaurant];
        cout << "\nRider " << bestRider + 1 << " is fastest. Full trip:" << endl << "  ";
        printPath(bestParent, restaurant);         // rider -> restaurant
        printPathTail(parentR, customer);          // restaurant -> customer
        cout << endl;
        cout << "  " << toRestaurant << " min to restaurant + " << normalTime
             << " min to customer = " << toRestaurant + normalTime << " min total" << endl;
    }

    // ---------- 3. Rush hour: double or block roads ----------
    cout << "\n--- Rush hour ---" << endl;
    while (true) {
        int a, b, option;
        cout << "\nRoad to change as 'a b' (-1 -1 to stop): ";
        cin >> a >> b;
        if (!cin || a == -1) break;
        if (a < 0 || a >= N || b < 0 || b >= N || roadTime[a][b] == 0) {
            cout << "  There is no road between those areas." << endl;
            continue;
        }
        cout << "1 = double the time, 2 = block the road: ";
        cin >> option;
        if (option == 1) {
            roadTime[a][b] *= 2;
            roadTime[b][a] = roadTime[a][b];
            cout << "  " << names[a] << " - " << names[b] << " now takes " << roadTime[a][b] << " min" << endl;
        } else if (option == 2) {
            roadTime[a][b] = 0;
            roadTime[b][a] = 0;
            cout << "  " << names[a] << " - " << names[b] << " is blocked" << endl;
        } else {
            cout << "  Invalid option." << endl;
            continue;
        }

        dijkstra(restaurant, distR, parentR);
        if (distR[customer] == INF) {
            cout << "  Delivery not possible to this area" << endl;
            continue;
        }
        cout << "  New fastest route: ";
        printPath(parentR, customer);
        cout << "  (" << distR[customer] << " min, "
             << distR[customer] - normalTime << " min added)" << endl;
    }

    cout << "Goodbye!" << endl;
    return 0;
}
""", aliases=('delivery', 'fooddeliveryapp', 'riders', 'lab11task4'),
    desc='Lab 11 T4: Dijkstra, 3 riders, rush hour', whole=True)

add("lab11.fibreInternet", r"""
// Task 5: Fibre Internet for Villages  (Minimum Spanning Tree: Kruskal + Prim)
// Only <iostream>: arrays and structs.
#include <iostream>
using namespace std;

const int MAX = 20;
const int MAX_EDGES = 200;
const int INF = 1000000000;

struct Edge {
    int u, v, cost;
};

int N;
string names[MAX];
Edge links[MAX_EDGES];       // all possible new cable links
int M;
Edge oldLinks[MAX_EDGES];    // already connected (cost 0)
int K;
int budget;
int costMatrix[MAX][MAX];    // for Prim: -1 = no link, 0 = old link, >0 = cost

// =====================================================================
//  Union-Find with parent[]  (Kruskal uses it to avoid cycles)
// =====================================================================
int parentUF[MAX];

int findSet(int x) {                         // follow parents up to the root
    if (parentUF[x] == x) return x;
    return findSet(parentUF[x]);
}

void unionSet(int a, int b) {                // join two groups
    parentUF[findSet(a)] = findSet(b);
}

// Selection sort: cheapest link first
void sortByCost(Edge arr[], int n) {
    for (int i = 0; i < n - 1; i++) {
        int minIdx = i;
        for (int j = i + 1; j < n; j++)
            if (arr[j].cost < arr[minIdx].cost) minIdx = j;
        Edge temp = arr[i];
        arr[i] = arr[minIdx];
        arr[minIdx] = temp;
    }
}

// =====================================================================
//  KRUSKAL: old links first, then new links cheapest to most expensive
// =====================================================================
int kruskal() {
    for (int i = 0; i < N; i++) parentUF[i] = i;     // every village alone

    cout << "\n=== Kruskal ===" << endl;
    for (int k = 0; k < K; k++) {
        int a = oldLinks[k].u, b = oldLinks[k].v;
        if (findSet(a) != findSet(b)) {
            unionSet(a, b);
            cout << "  Old link used: " << names[a] << " - " << names[b] << " (free)" << endl;
        }
    }

    Edge sorted[MAX_EDGES];
    for (int i = 0; i < M; i++) sorted[i] = links[i];
    sortByCost(sorted, M);

    int total = 0;
    for (int i = 0; i < M; i++) {
        int a = sorted[i].u, b = sorted[i].v;
        if (findSet(a) != findSet(b)) {              // different groups: no cycle
            unionSet(a, b);
            total += sorted[i].cost;
            cout << "  New link: " << names[a] << " - " << names[b]
                 << " (cost " << sorted[i].cost << ")" << endl;
        }
        // same group: this link would make a cycle, so skip it
    }
    cout << "  Kruskal total extra cost: " << total << endl;
    return total;
}

// =====================================================================
//  PRIM: old links cost 0. Starts a new tree if a village can't be reached
//  (so it gives the same answer as Kruskal even if the map is in pieces)
// =====================================================================
int prim() {
    int key[MAX], parent[MAX];
    bool inTree[MAX];
    for (int i = 0; i < N; i++) {
        key[i] = INF;
        parent[i] = -1;
        inTree[i] = false;
    }

    cout << "\n=== Prim ===" << endl;
    int total = 0;
    for (int count = 0; count < N; count++) {
        // 1. cheapest village not in the tree yet
        int u = -1;
        for (int i = 0; i < N; i++)
            if (!inTree[i] && (u == -1 || key[i] < key[u])) u = i;
        if (key[u] == INF) key[u] = 0;               // unreachable: start a new tree here
        inTree[u] = true;

        if (parent[u] != -1) {
            total += key[u];
            cout << "  " << names[parent[u]] << " - " << names[u];
            if (key[u] == 0) cout << " (old link, free)" << endl;
            else cout << " (cost " << key[u] << ")" << endl;
        }

        // 2. update: is the link u-v cheaper than v's current key?
        for (int v = 0; v < N; v++) {
            if (costMatrix[u][v] != -1 && !inTree[v] && costMatrix[u][v] < key[v]) {
                key[v] = costMatrix[u][v];
                parent[v] = u;
            }
        }
    }
    cout << "  Prim total extra cost: " << total << endl;
    return total;
}

// =====================================================================
//  Over budget: grow from village 0, cheapest link first, stop at the budget
// =====================================================================
void connectWithinBudget() {
    int key[MAX], parent[MAX];
    bool inTree[MAX];
    for (int i = 0; i < N; i++) {
        key[i] = INF;
        parent[i] = -1;
        inTree[i] = false;
    }
    key[0] = 0;

    int spent = 0, connected = 0;
    cout << "\nConnecting from " << names[0] << " within budget " << budget << ":" << endl;
    while (true) {
        int u = -1;
        for (int i = 0; i < N; i++)
            if (!inTree[i] && key[i] != INF && (u == -1 || key[i] < key[u])) u = i;
        if (u == -1) break;                          // nothing else reachable
        if (spent + key[u] > budget) break;          // next link is too expensive

        inTree[u] = true;
        spent += key[u];
        connected++;
        if (parent[u] == -1) cout << "  Start: " << names[u] << endl;
        else cout << "  + " << names[parent[u]] << " - " << names[u]
                  << " (cost " << key[u] << ", spent " << spent << ")" << endl;

        for (int v = 0; v < N; v++) {
            if (costMatrix[u][v] != -1 && !inTree[v] && costMatrix[u][v] < key[v]) {
                key[v] = costMatrix[u][v];
                parent[v] = u;
            }
        }
    }
    cout << "  Villages connected: " << connected << " (cost " << spent << ")" << endl;
}

// Villages not in village 0's group after Kruskal can never be connected to it
void printUnreachable() {
    cout << "\nVillages that can never be connected to " << names[0] << ": ";
    bool any = false;
    for (int i = 0; i < N; i++) {
        if (findSet(i) != findSet(0)) {
            if (any) cout << ", ";
            cout << names[i];
            any = true;
        }
    }
    if (!any) cout << "none";
    cout << endl;
}

bool validVillage(int x) { return x >= 0 && x < N; }

int main() {
    cout << "Number of villages (1 to " << MAX << "): ";
    cin >> N;
    if (N < 1 || N > MAX) { cout << "Invalid number of villages." << endl; return 0; }
    cin.ignore(1000, '\n');
    for (int i = 0; i < N; i++) {
        cout << "Village " << i << " name: ";
        getline(cin, names[i]);
    }

    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) costMatrix[i][j] = -1;

    int count;
    cout << "Number of possible cable links: ";
    cin >> count;
    M = 0;
    cout << "Enter each as 'a b cost':" << endl;
    for (int k = 0; k < count; k++) {
        int a, b, c;
        cin >> a >> b >> c;
        if (!validVillage(a) || !validVillage(b) || a == b || c < 0 || M == MAX_EDGES) {
            cout << "  Skipped invalid link " << a << " " << b << " " << c << endl;
            continue;
        }
        links[M].u = a; links[M].v = b; links[M].cost = c;
        M++;
        if (costMatrix[a][b] == -1 || c < costMatrix[a][b]) {
            costMatrix[a][b] = c;
            costMatrix[b][a] = c;
        }
    }

    cout << "Number of old links: ";
    cin >> count;
    K = 0;
    cout << "Enter each as 'a b':" << endl;
    for (int k = 0; k < count; k++) {
        int a, b;
        cin >> a >> b;
        if (!validVillage(a) || !validVillage(b) || a == b || K == MAX_EDGES) {
            cout << "  Skipped invalid old link " << a << " " << b << endl;
            continue;
        }
        oldLinks[K].u = a; oldLinks[K].v = b; oldLinks[K].cost = 0;
        K++;
        costMatrix[a][b] = 0;                        // old link costs nothing
        costMatrix[b][a] = 0;
    }

    cout << "Budget (lakh rupees): ";
    cin >> budget;

    int kTotal = kruskal();
    int pTotal = prim();

    if (kTotal == pTotal) cout << "\nBoth totals match: " << kTotal << " lakh" << endl;
    else cout << "\nTotals differ! Kruskal " << kTotal << ", Prim " << pTotal << endl;

    if (kTotal > budget) {
        cout << "Total " << kTotal << " is over the budget of " << budget << "." << endl;
        connectWithinBudget();
    } else {
        cout << "Total " << kTotal << " is within the budget of " << budget << "." << endl;
    }

    printUnreachable();
    return 0;
}
""", aliases=('fibre', 'fiber', 'villages', 'fiberinternet', 'lab11task5'),
    desc='Lab 11 T5: Kruskal + Prim, budget, unreachable villages', whole=True)


# =====================================================================
#  3. LOOKUP: name -> list of snippet keys
# =====================================================================
def normalize(name):
    """'deleteNode', 'delete_node' and 'Delete-Node' all become 'deletenode'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


NAME_INDEX = {}
for snip in REGISTRY.values():
    if snip.name in ("setup", "struct", "listNode"):
        continue                                   # building blocks, not requests
    for n in (snip.name,) + snip.aliases:
        NAME_INDEX.setdefault(normalize(n), [])
        if snip.key not in NAME_INDEX[normalize(n)]:
            NAME_INDEX[normalize(n)].append(snip.key)


# =====================================================================
#  4. PARSING THE SIGNATURE
#     "node* insert(node* root, int key)" -> name, [(type, argname), ...]
# =====================================================================
BUILTIN_TYPES = {"int", "char", "bool", "double", "float", "long", "string", "void", "const"}
HELPER_STRUCTS = {"ListNode", "ChainNode", "Slot", "Edge", "QNode"}   # not the tree's node type

# Names C++ won't accept for a function or variable
CPP_KEYWORDS = {
    "delete", "new", "int", "class", "struct", "return", "if", "else", "for", "while",
    "switch", "case", "default", "break", "continue", "this", "template", "typename",
    "public", "private", "protected", "operator", "namespace", "using", "bool", "char",
    "double", "float", "void", "long", "short", "const", "static", "true", "false",
    "auto", "do", "goto", "sizeof", "union", "enum", "friend", "virtual", "try",
    "catch", "throw", "signed", "unsigned", "volatile", "inline", "extern", "typedef",
}

SIGNATURE_RE = re.compile(r"""
    ^\s*
    (?:(?P<ret>[\w:<>]+[\s*&]*?)\s+)?   # optional return type, e.g. "node*" or "void"
    (?P<name>\w+)                        # function name
    \s*(?:\((?P<args>.*)\))?             # optional (arguments)
    \s*[;{]?\s*$
""", re.VERBOSE)


def parse_signature(text):
    """Return (name, args, struct_type). Raises ValueError if it can't parse."""
    text = re.sub(r"//.*$|/\*.*?\*/", "", text).strip()   # ignore C++ comments
    # "node *insert(...)" -> "node* insert(...)"
    text = re.sub(r"(\w)\s+\*\s*(\w+\s*\()", r"\1* \2", text)
    m = SIGNATURE_RE.match(text)
    if not m:
        raise ValueError("could not read that signature")

    args = []
    raw = (m.group("args") or "").strip()
    if raw and raw != "void":
        for part in raw.split(","):
            part = part.strip()
            part = re.sub(r"=.*$", "", part).strip()      # drop default values
            words = re.findall(r"[A-Za-z_]\w*|\*|&|\[\]", part)
            names = [w for w in words if re.match(r"[A-Za-z_]", w)]
            if len(names) >= 2:                           # "int key", "node* root"
                arg_name = names[-1]
                arg_type = part[: part.rfind(arg_name)].strip()
            else:                                         # type only, e.g. "int"
                arg_name, arg_type = None, part
            args.append((arg_type, arg_name))

    # A pointer to a non-builtin type is the user's struct name: "Node*", "AVLNode *"
    struct_type = None
    for t in [m.group("ret") or ""] + [a[0] for a in args]:
        found = re.match(r"\s*(?:struct\s+)?([A-Za-z_]\w*)\s*\*", t)
        if found and found.group(1) not in BUILTIN_TYPES | HELPER_STRUCTS:
            struct_type = found.group(1)
            break

    return m.group("name"), args, struct_type


# =====================================================================
#  5. CHOOSING WHICH SNIPPET THE USER MEANT
# =====================================================================
def choose(name, full_text, topic=None, struct_type=None):
    """Return (best_key, other_matches, note)."""
    note = ""
    keys = list(NAME_INDEX.get(normalize(name), []))

    if not keys and "by" in name_words(name):      # "topKByMarks" -> "topK"
        words = name_words(name)
        base = "".join(words[:words.index("by")])
        keys = list(NAME_INDEX.get(base, []))

    if not keys:                                   # typo? -> difflib suggestion
        close = difflib.get_close_matches(normalize(name), NAME_INDEX.keys(), n=1, cutoff=0.6)
        if not close:
            return None, [], f"no function called '{name}'. Try --list."
        note = f"'{name}' not found, using closest match '{close[0]}'."
        keys = list(NAME_INDEX[close[0]])

    if topic:                                      # --topic wins
        keys = [k for k in keys if k.startswith(topic + ".")]
        if not keys:
            return None, [], f"'{name}' is not in topic '{topic}'. Try --list {topic}."

    lowered = full_text.lower()

    def score(key):
        t = key.split(".")[0]
        s = sum(2 for word in TOPIC_HINTS.get(t, []) if word in lowered)
        if struct_type and t in ("bst", "avl"):
            s += 1                                 # a struct pointer means a tree
        return (-s, TOPIC_ORDER.index(t))          # higher score, then topic order

    keys.sort(key=score)
    return keys[0], keys[1:], note


# =====================================================================
#  6. DEPENDENCIES: DFS topological order (same idea as your graph lab!)
# =====================================================================
def collect(key, done, order):
    """Visit dependencies first, then add this key. 'done' stops repeats."""
    if key in done:
        return
    done.add(key)
    for dep in REGISTRY[key].deps:
        collect(dep, done, order)
    order.append(key)                              # added AFTER its dependencies


# =====================================================================
#  6b. DATA AWARENESS: what is being stored, and which member to order by
#
#  Every algorithm compares elements through ONE generated function,
#  comesBefore(a, b). For a plain int array it is just a < b (or a > b).
#  For a struct/class it compares the chosen member(s). If the guess is
#  wrong you edit that one function and every algorithm follows it.
#
#  The key is decided by the first rule that gives an answer:
#    1. explicit:   --key "marks desc, then age asc"
#                   or a comment on the signature / stub: // by marks desc
#    2. annotation: a member in YOUR struct with a comment // sort desc
#    3. convention: a member called toSort, sortKey or key
#    4. name:       the function name, e.g. sortByMarks, rankByRuns
#    5. guess:      the only number member, or one with a typical name
# =====================================================================
NUMERIC_TYPES = {"int", "long", "short", "double", "float", "unsigned", "char"}
DESC_WORDS = {"desc", "descending", "highest", "largest", "biggest", "most", "max",
              "top", "decreasing", "high", "best", "rank", "ranking", "reverse"}
ASC_WORDS = {"asc", "ascending", "lowest", "smallest", "fewest", "least", "min",
             "increasing", "earliest", "earlier", "low", "first", "lightest", "oldest"}
KEY_STOPWORDS = DESC_WORDS | ASC_WORDS | {
    "by", "then", "key", "keys", "sort", "sorted", "order", "and", "if", "same", "tie",
    "ties", "on", "the", "a", "of", "to", "with", "using", "is", "are", "equal", "goes",
    "comes", "after", "before", "use", "keep", "stays", "ahead", "should", "be", "in"}
CONVENTION_NAMES = ("tosort", "sortkey", "key")
LIKELY_KEYS = ("tosort", "urgency", "priority", "marks", "mark", "score", "runs", "points",
               "rating", "gpa", "cgpa", "salary", "price", "cost", "weight", "age",
               "time", "arrival", "value", "amount", "quantity", "token")
ID_LIKE = ("id", "roll", "rollno", "code", "phone", "number", "no")


def parse_structs(src):
    """Read struct/class definitions from C++ text.
    Returns {name: [(type, member, comment), ...]} in declaration order."""
    structs = {}
    for m in re.finditer(r"\b(?:struct|class)\s+(\w+)\s*\{(.*?)\}\s*;", src, re.DOTALL):
        members = []
        for line in m.group(2).split("\n"):
            comment = ""
            if "//" in line:
                line, comment = line.split("//", 1)
            line = re.sub(r"\b(public|private|protected)\s*:", "", line).strip()
            if not line or "(" in line:                 # skip blank lines and methods
                continue
            for stmt in line.split(";"):
                stmt = stmt.strip()
                d = re.match(r"(?:const\s+|static\s+|unsigned\s+)*([\w:<>]+)\s+(.+)$", stmt)
                if not d:
                    continue
                for piece in d.group(2).split(","):
                    nm = re.match(r"\s*\**\s*([A-Za-z_]\w*)", piece)
                    if nm:
                        members.append((d.group(1), nm.group(1), comment.strip().lower()))
        structs[m.group(1)] = members
    return structs


def direction_in(text):
    words = set(re.findall(r"[a-z]+", text.lower()))
    if words & DESC_WORDS:
        return "desc"
    if words & ASC_WORDS:
        return "asc"
    return None


def parse_key_text(text, members=None):
    """'marks desc, then age asc' -> [('marks', 'desc'), ('age', 'asc')].
    With known members, only real member names count as keys."""
    keys = []
    names = {m[1].lower(): m[1] for m in members} if members else None
    for word in re.findall(r"[A-Za-z_]\w*", text):
        low = word.lower()
        if low in DESC_WORDS or low in ASC_WORDS:
            if keys and keys[-1][1] is None:
                keys[-1] = (keys[-1][0], "desc" if low in DESC_WORDS else "asc")
            continue
        if names is not None:
            if low in names and all(k[0] != names[low] for k in keys):
                keys.append((names[low], None))
        elif low not in KEY_STOPWORDS:
            keys.append((word, None))
    return keys


def name_words(fn_name):
    """'sortByMarksDesc' -> ['sort', 'by', 'marks', 'desc']"""
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", fn_name)]


def choose_keys(elem, members, explicit, fn_name, default_dir):
    """Decide the ordering for a struct element. Returns (keys, how)."""
    # 1. explicit text (--key or a comment)
    if explicit:
        keys = parse_key_text(explicit, members)
        if keys:
            return keys, "from your --key / comment"
    if members:
        # 2. annotation comment on a member
        ann = [(m[1], direction_in(m[2])) for m in members
               if re.search(r"\b(sort|key|@key|@sort|order by)\b", m[2])]
        ties = [(m[1], direction_in(m[2])) for m in members
                if re.search(r"\b(then|tie|@then)\b", m[2]) and (m[1], direction_in(m[2])) not in ann]
        if ann:
            return ann[:1] + ties, f"from the // sort comment in struct {elem}"
        # 3. convention
        for m in members:
            if m[1].lower() in CONVENTION_NAMES:
                return [(m[1], direction_in(m[2]))], f"member '{m[1]}' (naming convention)"
        # 4. function name: sortByMarks -> marks
        words = name_words(fn_name)
        if "by" in words:
            wanted = words[words.index("by") + 1:]
            for w in wanted:
                for m in members:
                    if m[1].lower() == w or difflib.get_close_matches(w, [m[1].lower()], cutoff=0.8):
                        return [(m[1], None)], f"from the function name '{fn_name}'"
        # 5. guess
        numeric = [m for m in members if m[0] in NUMERIC_TYPES]
        not_id = [m for m in numeric if m[1].lower() not in ID_LIKE]
        for likely in LIKELY_KEYS:
            for m in not_id:
                if m[1].lower() == likely:
                    return [(m[1], None)], f"GUESSED '{m[1]}' (typical key name)"
        pool = not_id or numeric or members
        return [(pool[0][1], None)], f"GUESSED '{pool[0][1]}' (first number member)"
    # no struct definition available
    return [("toSort", None)], ("no struct definition and no --key, so using member 'toSort' "
                                "(convention). Add 'int toSort;' to your struct, or pass --key")


def element_type(args, topic):
    """The type being stored/sorted: 'Student arr[]' -> Student, 'int arr[]' -> int."""
    for arg_type, _ in args:
        pointer = "*" in arg_type
        base = re.sub(r"\b(const|struct)\b|[&*\s]", "", arg_type)
        if not base or base in HELPER_STRUCTS:
            continue
        if topic in ("bst", "avl") and pointer:
            continue                                   # node* root is the tree, not the data
        if base in ("int", "long", "double", "float", "short"):
            return base
        if base not in BUILTIN_TYPES:
            return base
    return None


def setup_data(shared, elem, fn_name, explicit, structs, topic, use_min, messages):
    """Fill shared[] with everything the macros need for this element type."""
    if topic == "heap":
        default_dir = "asc" if use_min or "min" in normalize(fn_name) else "desc"
    else:
        default_dir = direction_in(" ".join(name_words(fn_name))) or "asc"
    if explicit and direction_in(explicit):
        default_dir = direction_in(explicit)       # "// highest first" with no member named
    shared["E"] = elem
    if elem in BUILTIN_TYPES:
        shared["_struct"] = False
        shared["KT"] = elem
        d = None
        if explicit:
            d = direction_in(explicit)
        shared["_dir"] = d or default_dir
        shared["_keys"] = []
        shared["_show"] = None
        if elem != "int" or shared["_dir"] != "asc" or topic in ("heap", "sorting"):
            messages.append(f"order: {elem} values, {'highest' if shared['_dir'] == 'desc' else 'lowest'} first.")
        return
    members = structs.get(elem) if structs else None
    keys, how = choose_keys(elem, members, explicit, fn_name, default_dir)
    keys = [(k, d or (default_dir if i == 0 else "asc")) for i, (k, d) in enumerate(keys)]
    shared["_struct"] = True
    shared["_keys"] = keys
    shared["_dir"] = keys[0][1]
    types = {m[1]: m[0] for m in members} if members else {}
    shared["KT"] = types.get(keys[0][0], "int")
    strings = [m[1] for m in members if m[0] in ("string", "std::string")] if members else []
    shared["_show"] = strings[0] if strings else None
    order = ", then ".join(f"{k} {'high-to-low' if d == 'desc' else 'low-to-high'}" for k, d in keys)
    messages.append(f"{elem} records ordered by {order} - {how}. Edit comesBefore() to change it.")
    if members is None:
        messages.append(f"(struct {elem} not seen: run on your .cpp file so its members can be read)")


def expand_macros(code, shared):
    """KEY_OF(x), SHOW_OF(x), BEFORE(a, b), COMPARE(a, b) -> real C++."""
    is_struct = shared.get("_struct", False)
    keys = shared.get("_keys") or []
    k0 = keys[0][0] if keys else None
    show = shared.get("_show")
    desc = shared.get("_dir") == "desc"

    def key_of(m):
        x = m.group(1).strip()
        return f"{x}.{k0}" if is_struct else x

    def show_of(m):
        x = m.group(1).strip()
        if not is_struct:
            return x
        if show and show != k0:
            return f'{x}.{show} << "(" << {x}.{k0} << ")"'
        return f"{x}.{k0}"

    def before(m):
        a, b = m.group(1).strip(), m.group(2).strip()
        if is_struct:
            return f"comesBefore({a}, {b})"
        return f"{a} {'>' if desc else '<'} {b}"

    code = re.sub(r"KEY_OF\(([^()]*)\)", key_of, code)
    code = re.sub(r"SHOW_OF\(([^()]*)\)", show_of, code)
    code = re.sub(r"BEFORE\(([^(),]+),\s*([^(),]+)\)", before, code)
    code = re.sub(r"COMPARE\(([^(),]+),\s*([^(),]+)\)", r"comesBefore(\1, \2)", code)
    return code


def comes_before_code(shared):
    """The one function that decides the order."""
    elem = shared["E"]
    lines = ["int comparisons = 0;", "int tieBreaks = 0;", ""]
    if not shared.get("_struct"):
        op = ">" if shared.get("_dir") == "desc" else "<"
        lines += [f"bool comesBefore({elem} a, {elem} b) {{",
                  "    comparisons++;",
                  f"    return a {op} b;",
                  "}"]
        return "\n".join(lines)
    lines.append(f"bool comesBefore(const {elem}& a, const {elem}& b) {{")
    lines.append("    comparisons++;")
    for i, (k, d) in enumerate(shared["_keys"]):
        op = ">" if d == "desc" else "<"
        if i == 0:
            lines.append(f"    if (a.{k} != b.{k}) return a.{k} {op} b.{k};")
        else:
            lines.append(f"    if (a.{k} != b.{k}) {{")
            lines.append("        tieBreaks++;")
            lines.append(f"        return a.{k} {op} b.{k};")
            lines.append("    }")
    lines.append("    return false;")
    lines.append("}")
    return "\n".join(lines)


# =====================================================================
#  7. RENDERING: fill the ${placeholders}
# =====================================================================
def identifiers_in(code):
    """All C++ names used in a template, ignoring the ${...} placeholders."""
    return set(re.findall(r"\b[A-Za-z_]\w*\b", re.sub(r"\$\{\w+\}", " ", code)))


def render(snip, shared, user_fn=None, user_args=None, warnings=None):
    values = dict(shared)
    for p in snip.params:
        values[p] = p                              # default parameter names
    values["fn"] = Template(snip.default_fn).substitute(values)

    if user_fn and user_fn in CPP_KEYWORDS:
        warnings.append(f"'{user_fn}' is a C++ keyword, so the function is named "
                        f"'{values['fn']}' instead.")
    elif user_fn:
        values["fn"] = user_fn
    if user_args and len(user_args) != len(snip.params) and warnings is not None:
        warnings.append(f"{snip.key} takes {len(snip.params)} argument(s) {list(snip.params)}; "
                        f"you gave {len(user_args)}, so the default names were used.")
        user_args = None
    if user_args:
        taken = identifiers_in(snip.code)          # names the body already uses
        for placeholder, (_, arg_name) in zip(snip.params, user_args):
            if not arg_name or arg_name == placeholder:
                continue
            if arg_name in CPP_KEYWORDS:
                warnings.append(f"'{arg_name}' is a C++ keyword, kept '{placeholder}'.")
                continue
            if arg_name in taken:                  # would clash with a local variable
                warnings.append(f"kept '{placeholder}' instead of '{arg_name}' "
                                f"(the code already uses '{arg_name}' inside).")
                continue
            values[placeholder] = arg_name
    return expand_macros(Template(snip.code).substitute(values), shared)


def build_blocks(texts, topic=None, use_min=False, with_deps=True, skip=(),
                 structs=None, key_text=None, keep_names=False):
    """Turn signatures into code blocks. Returns (blocks, messages).

    blocks is a list of (key, code, request_index). request_index is the
    position of the signature that asked for it, or None for a helper.
    'skip' = keys not to emit as helpers (file mode places those itself).
    'structs' = struct definitions read from your file (file mode).
    'key_text' = --key, e.g. "marks desc, then age asc".
    """
    if isinstance(texts, str):
        texts = [texts]
    messages = []
    shared = dict(DEFAULTS)
    requests = []                                  # (key, name, args)
    elems, data_request, comment_text = [], None, ""

    # Pass 1: work out which snippet each signature means
    for text in texts:
        name, args, struct_type = parse_signature(text)
        key, others, note = choose(name, text, topic, struct_type)
        if note:
            messages.append(note)
        if key is None:
            return None, messages
        snip_topic = REGISTRY[key].topic
        if struct_type and snip_topic in ("bst", "avl"):
            shared["T"] = struct_type
        comment = " ".join(re.findall(r"//(.*)$", text))
        if comment.strip():
            comment_text += " " + comment
        e = element_type(args, snip_topic)
        if e:
            elems.append(e)
        if snip_topic in ("sorting", "heap", "bst", "avl") and data_request is None:
            data_request = (name, snip_topic)
        if snip_topic == "heap" and "min" in normalize(name):
            use_min = True                         # extractMin anywhere = min-heap
        extra = f" Also matches: {', '.join(others)} (pick with --topic)." if others else ""
        messages.append(f"{name} -> {key}.{extra}")
        requests.append((key, name, args))

    # What is stored? A struct beats int; a tree's 'data' member tells us too
    struct_elems = [e for e in elems if e not in BUILTIN_TYPES]
    elem = struct_elems[0] if struct_elems else (elems[0] if elems else "int")
    if structs and shared["T"] in structs and not struct_elems:
        for mtype, mname, _ in structs[shared["T"]]:
            if mname == "data" and mtype not in BUILTIN_TYPES:
                elem = mtype
    if data_request:
        setup_data(shared, elem, data_request[0], key_text or comment_text.strip(),
                   structs, data_request[1], use_min, messages)
    shared["Mode"] = "Min" if shared["_dir"] == "asc" else "Max"
    shared["RADIX_DESC"] = "true" if shared["_dir"] == "desc" else "false"
    shared["best"] = "smallest" if shared["_dir"] == "asc" else "largest"

    # Pass 2: dependencies first (DFS order), each block only once
    done = set(skip)
    blocks = []
    for index, (key, name, args) in enumerate(requests):
        snip = REGISTRY[key]
        order = []
        if with_deps:
            for dep in snip.deps:
                collect(dep, done, order)
        for k in order:
            blocks.append((k, render(REGISTRY[k], shared), None))
        if key in done and key not in skip:
            continue                               # already written earlier
        done.add(key)
        known = [normalize(snip.name)] + [normalize(a) for a in snip.aliases]
        matched_by_name = normalize(name) in known or "by" in name_words(name)
        user_fn = name if (matched_by_name or keep_names) else None
        blocks.append((key, render(snip, shared, user_fn, args, messages), index))

    # The ordering function, written once, before anything that uses it
    if any("comesBefore(" in code for _, code, _ in blocks):
        blocks.insert(0, ("data.comesBefore", comes_before_code(shared), None))
    return blocks, messages


def strip_cpp_comments(code):
    """Remove // and /* */ comments, but never inside "strings" or 'c'haracters.
    Walks the text one character at a time (a tiny state machine)."""
    code = "\n".join(line for line in code.split("\n")
                     if not line.strip().startswith("//"))
    out, i, n = [], 0, len(code)
    while i < n:
        ch = code[i]
        if ch in "\"'":                            # copy a string/char literal whole
            j = i + 1
            while j < n and code[j] != ch:
                j += 2 if code[j] == "\\" else 1
            out.append(code[i:j + 1])
            i = j + 1
        elif code.startswith("//", i):
            while i < n and code[i] != "\n":
                i += 1
        elif code.startswith("/*", i):
            end = code.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            out.append(ch)
            i += 1
    lines = [line.rstrip() for line in "".join(out).split("\n")]
    tidy = []
    for line in lines:                              # no double blank lines
        if line == "" and tidy and tidy[-1] == "":
            continue
        tidy.append(line)
    return "\n".join(tidy).strip("\n")


MARKER = "//"                                       # marks where generated code starts


def generate(texts, topic=None, use_min=False, with_deps=True, full=False, comments=False,
             key_text=None, structs=None):
    """The whole pipeline: signature(s) in, C++ out. Returns (code, messages).

    texts can be one string or a list of strings. Asking for several functions
    at once gives ONE program where shared helpers appear only once.
    """
    blocks, messages = build_blocks(texts, topic, use_min, with_deps,
                                    structs=structs, key_text=key_text)
    if blocks is None:
        return None, messages
    code = "\n\n".join(code for _, code, _ in blocks)
    has_main = any(k in REGISTRY and REGISTRY[k].whole for k, _, _ in blocks)
    if full and not has_main:
        code = ("#include <iostream>\nusing namespace std;\n\n" + code +
                "\n\nint main() {\n\n    return 0;\n}")
    if not comments:
        code = strip_cpp_comments(code)
    return MARKER + "\n" + code + "\n", messages


# =====================================================================
#  7b. FILE MODE: fill in empty functions inside your own .cpp file
#      e.g. "node* deleteNode(node* root, int key) {}"  ->  full body
# =====================================================================
STUB_RE = re.compile(
    r"^(?P<sig>[A-Za-z_][\w:<>*& \t]*?\b(?P<name>\w+)\s*\([^()]*\))\s*\{\s*\}",
    re.MULTILINE)
NOT_FUNCTIONS = {"main", "if", "while", "for", "switch", "return"}


def defined_names(code):
    """Names a piece of C++ defines at the top level: structs, functions, globals."""
    names = set(re.findall(r"\bstruct\s+(\w+)\s*\{", code))
    names |= set(re.findall(r"^[A-Za-z_][\w:<>*& \t]*?\b(\w+)\s*\([^;{]*\)\s*\{",
                            code, re.MULTILINE))
    names |= set(re.findall(r"^(?:const\s+)?[A-Za-z_]\w*[\s*]+(\w+)\s*(?:\[[^\]]*\])*"
                            r"\s*(?:=[^;]*)?;", code, re.MULTILINE))
    return names - NOT_FUNCTIONS


def top_level_chunks(code):
    """Split C++ into top-level pieces using brace depth: each global line,
    struct or function becomes one chunk (comments stay with what follows)."""
    chunks, current, depth = [], [], 0
    for line in code.split("\n"):
        current.append(line)
        depth += line.count("{") - line.count("}")
        stripped = re.sub(r"//.*$", "", line).strip()
        if depth == 0 and stripped and (stripped.endswith(";") or stripped.endswith("}")):
            chunks.append("\n".join(current))
            current = []
    if current and "".join(current).strip():
        chunks.append("\n".join(current))
    return chunks


def prototype(code):
    """'node* f(node* r, int k) {' -> 'node* f(node* r, int k);' (last function in the block)."""
    heads = re.findall(r"^([A-Za-z_][^\n;{}]*\))\s*\{", code, re.MULTILINE)
    heads = [h for h in heads if not h.startswith("struct")]
    return heads[-1].strip() + ";" if heads else None


def fill_file(path, args):
    src = open(path).read()
    stubs = [m for m in STUB_RE.finditer(src) if m.group("name") not in NOT_FUNCTIONS]
    if not stubs:
        print("No empty functions found. Write one like this, then run again:", file=sys.stderr)
        print("    node* deleteNode(node* root, int key) {}", file=sys.stderr)
        return False

    # Hint the topic from the file: a struct with a 'height' field means AVL
    hint = ""
    if re.search(r"struct\s+\w+\s*\{[^}]*\bheight\b", src):
        hint = " avl"
    elif re.search(r"\bheap\s*\[|heapSize", src):
        hint = " heap"
    elif re.search(r"\badj\s*\[", src):
        hint = " graph"

    def stub_comment(m):
        """A comment on the stub's line, or on the line just above it."""
        line_end = src.find("\n", m.end())
        after = src[m.end(): line_end if line_end != -1 else len(src)]
        found = re.findall(r"//(.*)$", after)
        before_lines = src[:m.start()].rstrip("\n").split("\n")
        above = before_lines[-1].strip() if before_lines else ""
        if above.startswith("//"):
            found.append(above[2:])
        return " ".join(found).strip()

    signatures = []
    for m in stubs:
        sig = m.group("sig")
        if hint:
            sig += f" /*{hint} */"                 # topic hint (not a sort-key comment)
        note = stub_comment(m)
        if note:
            sig += " // " + note
        signatures.append(sig)
    stub_names = {m.group("name") for m in stubs}
    existing = defined_names(STUB_RE.sub("", src)) - stub_names

    # First find which snippet each stub is, so those aren't also added as helpers
    request_keys = []
    for sig in signatures:
        name, _, st = parse_signature(sig)
        key, _, _ = choose(name, sig, args.topic, st)
        if key is None:
            print(f"// could not match '{name}'. Try --list.", file=sys.stderr)
            return False
        request_keys.append(key)

    try:
        blocks, messages = build_blocks(signatures, args.topic, args.min,
                                        not args.no_deps, skip=request_keys,
                                        structs=parse_structs(src), key_text=args.key,
                                        keep_names=True)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return False
    if blocks is None:
        for m in messages:
            print(f"// {m}", file=sys.stderr)
        return False

    helpers, bodies = [], {}
    for key, code, index in blocks:
        if not args.comments:
            code = strip_cpp_comments(code)
        if index is not None:
            bodies[index] = code
            continue
        keep, skipped = [], set()
        for chunk in top_level_chunks(code):
            clash = defined_names(chunk) & existing
            if clash:
                skipped |= clash                   # the file already has this piece
            else:
                keep.append(chunk)
        if keep:
            helpers.append("\n".join(keep).strip("\n"))
        if skipped and keep:
            messages.append(f"added part of {key} (already had: {', '.join(sorted(skipped))}).")
        elif skipped:
            messages.append(f"skipped helper {key} (your file already has {', '.join(sorted(skipped))}).")
        else:
            messages.append(f"added helper {key}.")

    # Prototypes let stubs call each other in any order
    protos = [prototype(bodies[i]) for i in sorted(bodies) if prototype(bodies[i])]

    # Replace stubs from the end, so earlier positions don't shift
    out = src
    for i in reversed(range(len(stubs))):
        m = stubs[i]
        if i in bodies:
            out = out[:m.start()] + MARKER + "\n" + bodies[i] + out[m.end():]
    insert_at = stubs[0].start()
    extra = ""
    if helpers or protos:
        extra += MARKER + "\n"
    if helpers:
        extra += "\n\n".join(helpers) + "\n\n"
    if protos:
        extra += "\n".join(protos) + "\n\n"
    out = out[:insert_at] + extra + out[insert_at:]

    target = args.output or path                   # default: edit the original file
    if target == path and not args.no_backup:
        with open(path + ".bak", "w") as f:        # safety copy of the old version
            f.write(src)
    with open(target, "w") as f:
        f.write(out)
    for msg in messages:
        print(f"// {msg}", file=sys.stderr)
    print(f"// filled {len(bodies)} function(s) in {target}", file=sys.stderr)
    if target == path and not args.no_backup:
        print(f"// old version saved as {path}.bak", file=sys.stderr)
    return True


# =====================================================================
#  8. --list
# =====================================================================
def print_list(topic=None):
    for t in TOPIC_ORDER:
        if topic and t != topic:
            continue
        print(f"\n[{t}]")
        for snip in REGISTRY.values():
            if snip.topic != t or snip.name in ("setup", "struct", "listNode"):
                continue
            params = ", ".join(snip.params)
            extra = f"   (also: {', '.join(snip.aliases[:4])})" if snip.aliases else ""
            print(f"  {snip.name}({params})  - {snip.desc}{extra}")


# =====================================================================
#  9. COMMAND LINE + INTERACTIVE MODE
# =====================================================================
def run_once(texts, args):
    try:
        code, messages = generate(texts, args.topic, args.min, not args.no_deps, args.full,
                                  args.comments, args.key)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return False
    for m in messages:
        print(f"// {m}", file=sys.stderr)
    if code is None:
        return False
    if args.output:
        with open(args.output, "w") as f:
            f.write(code)
        print(f"// written to {args.output}", file=sys.stderr)
    else:
        print(code)
    return True


def interactive(args):
    print("C++ code generator. Type a signature or a name. Several: separate with ';'.")
    print("Options after it: --topic avl  --min  --full  --no-deps  --comments")
    print("Commands: list, list graph, quit")
    while True:
        try:
            text = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text in ("quit", "exit", "q"):
            break
        if text.startswith("list"):
            parts = text.split()
            print_list(parts[1] if len(parts) > 1 else None)
            continue
        # Options typed after the signature, e.g. "extract --min" or "insert --topic avl"
        local = argparse.Namespace(**vars(args))
        words = text.split()
        if "--min" in words:
            local.min = True
        if "--full" in words:
            local.full = True
        if "--no-deps" in words:
            local.no_deps = True
        if "--comments" in words:
            local.comments = True
        if "--topic" in words and words.index("--topic") + 1 < len(words):
            local.topic = words[words.index("--topic") + 1]
            if local.topic not in TOPIC_ORDER:
                print(f"unknown topic '{local.topic}'. Topics: {', '.join(TOPIC_ORDER)}")
                continue
        text = re.sub(r"--topic\s+\w+|--min|--full|--no-deps|--comments", "", text).strip()
        # several functions on one line: separate them with ";"
        run_once([t for t in text.split(";") if t.strip()], local)


def main():
    parser = argparse.ArgumentParser(
        description="Generate C++ data-structure code from a function signature.")
    parser.add_argument("signatures", nargs="*",
                        help='e.g. "node* insert(node* root, int key)" or just "dijkstra". '
                             'Give several to get one combined program.')
    parser.add_argument("--topic", choices=TOPIC_ORDER, help="force a topic")
    parser.add_argument("--min", action="store_true", help="heap: make it a min-heap")
    parser.add_argument("--no-deps", action="store_true", help="only the function itself")
    parser.add_argument("--full", action="store_true", help="add #include and main()")
    parser.add_argument("--key", help='what to order records by, e.g. "marks desc, then age asc"')
    parser.add_argument("--comments", action="store_true",
                        help="keep the explanation comments in the C++ (default: none)")
    parser.add_argument("-o", "--output", help="write to a .cpp file "
                        "(file mode: write here instead of editing the original)")
    parser.add_argument("--no-backup", action="store_true",
                        help="file mode: don't save a .bak copy of the original")
    parser.add_argument("--list", nargs="?", const="all", metavar="TOPIC",
                        help="show every function (optionally one topic)")
    args = parser.parse_args()

    if args.list:
        print_list(None if args.list == "all" else args.list)
    elif len(args.signatures) == 1 and os.path.isfile(args.signatures[0]):
        sys.exit(0 if fill_file(args.signatures[0], args) else 1)
    elif args.signatures:
        sys.exit(0 if run_once(args.signatures, args) else 1)
    else:
        interactive(args)


if __name__ == "__main__":
    main()