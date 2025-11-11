import streamlit as st

class IdAllocator:
    """Global ID allocator living in session state. Deterministic bump-on-collision."""
    def __init__(self):
        self.used_node_ids = set()
        self.used_net_ids = set()
        self.next_node_id = 1000
        self.next_net_id  = 500

    def reset_nodes(self):
        self.used_node_ids = set()
        self.next_node_id = 1000

    def reset_nets(self):
        self.used_net_ids = set()
        self.next_net_id = 500

    def reserve_nodes(self, ids):
        for i in ids:
            if isinstance(i, int):
                self.used_node_ids.add(i)

    def reserve_nets(self, ids):
        for i in ids:
            if isinstance(i, int):
                self.used_net_ids.add(i)

    def alloc_node_id(self, prefer: int | None = None) -> int:
        candidate = int(prefer) if prefer is not None else int(self.next_node_id)
        while candidate in self.used_node_ids:
            candidate += 1
        self.used_node_ids.add(candidate)
        self.next_node_id = candidate + 1
        return candidate

    def alloc_net_id(self, prefer: int | None = None) -> int:
        candidate = int(prefer) if prefer is not None else int(self.next_net_id)
        while candidate in self.used_net_ids:
            candidate += 1
        self.used_net_ids.add(candidate)
        self.next_net_id = candidate + 1
        return candidate

def get_id_allocator() -> IdAllocator:
    if "id_alloc" not in st.session_state:
        st.session_state.id_alloc = IdAllocator()
    return st.session_state.id_alloc
