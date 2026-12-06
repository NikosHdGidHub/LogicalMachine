"""Iterative Kosaraju, yielding SCCs in dependency order."""
def components(edges):
    reverse = {k:[] for k in edges}
    for k,targets in edges.items():
        for t in targets:
            reverse[t].append(k)
    seen, order = set(), []
    for root in edges:
        if root in seen: continue
        seen.add(root)
        stack = [(root,iter(edges[root]))]
        while stack:
            k, children = stack[-1]
            child = next(children,None)
            if child is None:
                order.append(k)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child,iter(edges[child])))
    seen.clear()
    for root in reversed(order):
        if root in seen: continue
        group, stack = [], [root]
        seen.add(root)
        while stack:
            k = stack.pop()
            group.append(k)
            for child in reverse[k]:
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        yield group
