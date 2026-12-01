"""Use a nearby connected public network when the closest node is isolated."""

import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree


METRES_PER_MINUTE = 4000 / 60
MAX_ORIGIN_CONNECTOR_M = 700
MAX_TARGET_CONNECTOR_M = 500
MAX_ALTERNATIVE_CONNECTOR_M = 75


def load_components(path, graph=None):
    labels_path = path / 'components.npy'
    sizes_path = path / 'component_sizes.npy'
    if graph is not None:
        graph_mtime = (path / 'walking_graph.npz').stat().st_mtime
        if not all(p.is_file() and p.stat().st_mtime >= graph_mtime for p in (labels_path, sizes_path)):
            count, labels = connected_components(graph, directed=True, connection='weak')
            np.save(labels_path, labels)
            np.save(sizes_path, np.bincount(labels, minlength=count))
    if not labels_path.is_file() or not sizes_path.is_file():
        return None, None
    labels = np.load(labels_path, mmap_mode='r')
    return labels, int(np.load(sizes_path).argmax())


class NetworkAccess:
    def __init__(self, x, y, nodes, labels=None, main_component=None, *, tree=None):
        self.nodes = nodes
        self.tree = tree if tree is not None else cKDTree(np.column_stack((x[nodes], y[nodes])))
        self.labels = labels
        self.main_component = main_component
        self.main_nodes = None
        self.main_tree = None
        if labels is not None:
            main_nodes = nodes[labels[nodes] == main_component]
            if 0 < len(main_nodes) < len(nodes):
                self.main_nodes = main_nodes
                self.main_tree = cKDTree(np.column_stack((x[main_nodes], y[main_nodes])))

    def candidates(self, points, limit_m):
        """Return at most two nodes and their explicit straight-line connectors."""
        distances, indices = self.tree.query(points)
        primary = self.nodes[indices]
        nodes = np.column_stack((primary, primary))
        connectors = np.column_stack((distances, np.full(len(points), np.inf)))
        if self.main_tree is not None:
            isolated = self.labels[primary] != self.main_component
            if isolated.any():
                extra_distances, local = self.main_tree.query(points[isolated])
                nodes[isolated, 1] = self.main_nodes[local]
                connectors[isolated, 1] = np.where(
                    extra_distances <= MAX_ALTERNATIVE_CONNECTOR_M, extra_distances, np.inf
                )
        connectors[connectors > limit_m] = np.inf
        return nodes, connectors


def route_costs(field, nodes, connectors):
    return field[nodes] + connectors / METRES_PER_MINUTE


def assign_facility_approaches(row, nodes, connectors):
    row['network_node'] = int(nodes[0])
    row['connector_m'] = round(float(connectors[0]), 1)
    row['routable'] = bool(connectors[0] <= MAX_TARGET_CONNECTOR_M)
    row['access_nodes'] = [
        [int(node), round(float(connector), 1)]
        for node, connector in zip(nodes, connectors) if connector <= MAX_TARGET_CONNECTOR_M
    ]
